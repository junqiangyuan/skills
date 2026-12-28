"""代理 DNS 探针和 Mihomo 示例的测试：用假节点跑模板，核对分组和规则；装了 Mihomo 内核时再用 -t 校验。不连网。

内核默认找 PATH 里的 mihomo 和 macOS 上 Clash Verge Rev 自带的，也可以用 MIHOMO_BIN 指定。
"""
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "examples" / "mihomo" / "assets"
VERGE = "/Applications/Clash Verge.app/Contents/MacOS/verge-mihomo"
MIHOMO = os.environ.get("MIHOMO_BIN") or shutil.which("mihomo") or (VERGE if os.path.exists(VERGE) else None)
NAMES = ["剩余流量：10GB", "香港 01", "深港专线转台湾 01", "台湾转香港 02", "Japan 01", "美国 01"]
BUILTIN = {"DIRECT", "REJECT"}

sys.dont_write_bytecode = True  # 缓存文件会带上本机路径
spec = importlib.util.spec_from_file_location("dns_probe", ROOT / "skills" / "proxy-debug" / "scripts" / "dns-probe.py")
dp = importlib.util.module_from_spec(spec)
spec.loader.exec_module(dp)


def render(template, edits=(), names=NAMES):
    src = (ASSETS / template).read_text()
    for old, new in edits:
        assert src.count(old) == 1, old
        src = src.replace(old, new)
    proxies = [{"name": n, "type": "socks5", "server": "127.0.0.1", "port": 1} for n in names]
    r = subprocess.run(["node", "-e", f"{src}\nconsole.log(JSON.stringify(main({json.dumps({'proxies': proxies})})))"],
                       capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError(r.stderr)
    return json.loads(r.stdout)


EXITS = "{ claude: [], chatgpt: [], grok: [], google: [], steam: [] }"
RELAY = [('{ server: "", port: 0 }', '{ server: "192.168.0.2", port: 7890 }')]


class Templates(unittest.TestCase):
    def check(self, cfg):
        """规则、分组、规则集之间的引用都存在；有内核就再校验一次。"""
        groups = {g["name"]: g["proxies"] for g in cfg["proxy-groups"]}
        known = set(groups) | {p["name"] for p in cfg["proxies"]} | BUILTIN
        for members in groups.values():
            self.assertTrue(members)
            self.assertLessEqual(set(members), known)
        for rule in cfg["rules"]:
            f = rule.removesuffix(",no-resolve").split(",")
            self.assertIn(f[-1], known, rule)
            if f[0] == "RULE-SET":
                self.assertIn(f[1], cfg["rule-providers"])
        if MIHOMO:
            with tempfile.TemporaryDirectory() as d:
                # JSON 是合法的 YAML，拼在 DNS 覆写后面一起校验
                body = (ASSETS / "dns_config.yaml").read_text()
                body += "\n".join(f"{json.dumps(k)}: {json.dumps(v, ensure_ascii=False)}" for k, v in cfg.items())
                Path(d, "config.yaml").write_text(body)
                r = subprocess.run([MIHOMO, "-t", "-d", d], capture_output=True, text=True, timeout=60)
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return groups

    def test_standalone_default(self):
        g = self.check(render("standalone.js"))
        self.assertEqual(g["🇹🇼 台湾节点"], ["深港专线转台湾 01"])
        self.assertEqual(g["🇭🇰 香港节点"], ["香港 01", "台湾转香港 02"])
        self.assertNotIn("剩余流量：10GB", g["🚀 手动切换"])
        self.assertNotIn("🟣 Claude", g)

    def test_standalone_choices(self):
        cfg = render("standalone.js", [
            (EXITS, '{ claude: ["JP", "US"], chatgpt: [], grok: [], google: ["HK"], steam: [] }'),
            ('DEFAULT_REGION = ""', 'DEFAULT_REGION = "US"'),
            ("EXTRA_LAN = []", 'EXTRA_LAN = ["203.0.113.0/24"]')])
        g = self.check(cfg)
        self.assertEqual(g["🟣 Claude"], ["Japan 01", "美国 01"])
        self.assertEqual(g["🚀 节点选择"][0], "🇺🇸 美国节点")
        self.assertIn("RULE-SET,anthropic,🟣 Claude", cfg["rules"])
        self.assertEqual(cfg["rules"][0], "IP-CIDR,203.0.113.0/24,DIRECT,no-resolve")

    def test_missing_region_is_an_error(self):
        with self.assertRaisesRegex(RuntimeError, "没有 SG 节点"):
            render("standalone.js", [(EXITS, EXITS.replace("claude: []", 'claude: ["SG"]'))])

    def test_relay(self):
        g = self.check(render("relay.js", RELAY))
        self.assertEqual(g["🚀 出口"], ["🏠 中转", "🆘 本机兜底"])
        self.assertNotIn("🏠 中转", g["🆘 本机兜底"])

    def test_relay_without_subscription(self):
        self.assertEqual(self.check(render("relay.js", RELAY, []))["🚀 出口"], ["🏠 中转"])

    def test_relay_must_be_filled(self):
        with self.assertRaisesRegex(RuntimeError, "先填中转机"):
            render("relay.js")


class DnsProbe(unittest.TestCase):
    def test_iface_skips_tun(self):
        routes = "default  link#20  UCS  utun4\ndefault  10.0.0.1  UGScg  en7\n"
        self.assertEqual(dp.parse_iface(routes), "en7")
        self.assertIsNone(dp.parse_iface(""))

    def test_dhcp_dns(self):
        self.assertEqual(dp.parse_dhcp_dns("domain_name_server (ip_mult): {10.0.0.1, 10.0.0.2}"), ["10.0.0.1", "10.0.0.2"])
        self.assertEqual(dp.parse_dhcp_dns(""), [])

    def test_public_queries_require_opt_in(self):
        for args, expected in [([], ["10.0.0.1"]), (["10.0.0.2"], ["10.0.0.2"]),
                               (["--public"], ["10.0.0.1", *dp.PUBLIC_SERVERS])]:
            with self.subTest(args=args), patch.object(sys, "platform", "darwin"), \
                    patch.object(dp, "run", side_effect=["default gw flags en0", "domain_name_server (ip_mult): {10.0.0.1}"]), \
                    patch.object(dp, "query") as query, patch.object(dp, "system_lookup", return_value=[]), \
                    patch.object(dp, "doh_lookup", return_value=[]) as doh, patch("builtins.print"):
                dp.main(["example.org", *args])
                self.assertCountEqual([c.args[0] for c in query.call_args_list], expected)
                self.assertEqual(doh.call_count, int("--public" in args))

    def test_hint(self):
        self.assertIn("安全 DNS", dp.hint(["192.0.2.1"], ["198.51.100.1"]))
        self.assertIsNone(dp.hint(["198.18.0.5"], ["198.51.100.1"]))


if __name__ == "__main__":
    unittest.main()
