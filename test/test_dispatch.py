"""dispatch.py 的测试：用假的会话记录和假的打开命令，不碰真实的 WorkBuddy 和 agent-cast。"""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from urllib.parse import parse_qs, urlparse

SCRIPT = Path(__file__).resolve().parent.parent / "dispatch" / "dispatch.py"


class DispatchTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.log = self.root / "wb" / "projects" / "p" / "s.jsonl"
        self.log.parent.mkdir(parents=True)
        self.opened = self.root / "opened"
        opener = self.root / "open.sh"
        opener.write_text(f'#!/bin/sh\nprintf "%s" "$1" > "{self.opened}"\n')
        opener.chmod(0o755)
        self.cast_py = self.root / "cast.py"
        self.cast_py.write_text("import sys; print(sys.argv[1:]); sys.exit(3)")
        self.task = self.root / "task.md"
        self.task.write_text("改 A & B，保留 100%", encoding="utf-8")
        self.env = {
            **os.environ,
            "WORKBUDDY_HOME": str(self.root / "wb"),
            "DISPATCH_STATE": str(self.root / "state"),
            "DISPATCH_OPEN": str(opener),
            "AGENT_CAST_PY": str(self.cast_py),
            "DISPATCH_SENDER": str(self.root / "none"),
        }

    def run_it(self, *args):
        return subprocess.run([sys.executable, str(SCRIPT), *args], env=self.env, capture_output=True, text=True)

    def send(self):
        out = self.run_it("wb", "send", str(self.task))
        self.assertEqual(out.returncode, 2, out.stderr)  # 测试里默认没装小程序
        return out.stdout.split("编号：")[1].split()[0]

    def wait(self, job, *more):
        return self.run_it("wb", "wait", job, "--timeout", "0.001", *more)

    def write(self, *records):
        with open(self.log, "a", encoding="utf-8") as f:
            for r in records:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")

    @staticmethod
    def msg(role, text):
        return {"type": "message", "role": role, "content": [{"type": "text", "text": text}]}

    @staticmethod
    def end(reason="end_turn"):
        return {"type": "acp-terminal-state", "stopReason": reason}

    def prompt(self):
        return parse_qs(urlparse(self.opened.read_text()).query)["prompt"][0]

    def test_链接带编号和任务全文(self):
        job = self.send()
        self.assertIn(f"[dispatch:{job}]", self.prompt())
        self.assertIn("改 A & B，保留 100%", self.prompt())

    def test_过长的任务只带路径(self):
        self.task.write_text("长" * 9000, encoding="utf-8")
        self.send()
        self.assertLess(len(self.prompt()), 8000)
        self.assertIn(str(self.task.resolve()), self.prompt())

    def test_完成后返回本轮最后回复(self):
        job = self.send()
        self.write(self.msg("user", "别的任务"), self.msg("assistant", "旧回复"), self.end(),
                   self.msg("user", f"[dispatch:{job}] x"), self.msg("assistant", "过程"), self.msg("assistant", "结果"), self.end())
        out = self.wait(job)
        self.assertEqual((out.returncode, out.stdout.strip()), (0, "结果"))

    def test_第二轮(self):
        job = self.send()
        self.write(self.msg("user", f"[dispatch:{job}]"), self.msg("assistant", "一"), self.end())
        self.assertEqual(self.wait(job, "--round", "2").returncode, 3)
        self.write(self.msg("user", "继续"), self.msg("assistant", "二"), self.end())
        self.assertEqual(self.wait(job, "--round", "2").stdout.strip(), "二")

    def test_未发送和结果未知分开报(self):
        job = self.send()
        self.assertEqual(self.wait(job).returncode, 2)
        self.write(self.msg("user", f"[dispatch:{job}]"), self.msg("assistant", "进行中"))
        self.assertEqual(self.wait(job).returncode, 3)

    def test_取消不算完成(self):
        job = self.send()
        self.write(self.msg("user", f"[dispatch:{job}]"), self.msg("assistant", "一半"), self.end("cancelled"))
        self.assertEqual(self.wait(job).returncode, 4)

    def test_助手消息里的编号不算已发送(self):
        job = self.send()
        self.write(self.msg("assistant", f"[dispatch:{job}]"), self.end())
        self.assertEqual(self.wait(job).returncode, 2)

    def test_没写完的行被跳过(self):
        job = self.send()
        self.write(self.msg("user", f"[dispatch:{job}]"))
        with open(self.log, "a", encoding="utf-8") as f:
            f.write('{"type": "acp-term')
        self.assertEqual(self.wait(job).returncode, 3)

    def test_上一个没发送时拦住新任务(self):
        self.send()
        self.assertEqual(self.run_it("wb", "send", str(self.task)).returncode, 1)
        self.assertEqual(self.run_it("wb", "send", str(self.task), "--force").returncode, 2)

    def test_上一个已发送后可以再派(self):
        job = self.send()
        self.write(self.msg("user", f"[dispatch:{job}]"))
        self.send()

    def sender(self, body):
        path = self.root / "sender"
        path.write_text(f"#!/bin/sh\n{body}\n", encoding="utf-8")
        path.chmod(0o755)
        self.env["DISPATCH_SENDER"] = str(path)

    def test_自动发送后以会话记录为准(self):
        self.sender(f"""printf '{{"type":"message","role":"user","content":[{{"text":"%s"}}]}}\\n' "$(head -n 1 "$1")" >> "{self.log}"
printf sent > "$2" """)
        out = self.run_it("wb", "send", str(self.task))
        self.assertEqual((out.returncode, "已自动发送" in out.stdout), (0, True))

    def test_自动发送失败时说明原因(self):
        self.sender('printf no-permission > "$2"')
        out = self.run_it("wb", "send", str(self.task))
        self.assertEqual(out.returncode, 2)
        self.assertIn("没有自动发送：还没授权", out.stderr)

    def test_同时派活时只放行一个(self):
        procs = [subprocess.Popen([sys.executable, str(SCRIPT), "wb", "send", str(self.task)], env=self.env,
                                  stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) for _ in range(2)]
        self.assertEqual(sorted(p.wait() for p in procs), [1, 2])

    def test_记录丢失不会一直拦住(self):
        job = self.send()
        (self.root / "state" / f"{job}.json").unlink()
        self.send()

    def test_cast必须点名并透传退出码(self):
        self.assertEqual(self.run_it("cast", "ask", ".", "问").returncode, 1)
        out = self.run_it("cast", "ask", ".", "问", "--to", "codex")
        self.assertEqual(out.returncode, 3)
        self.assertIn("'run', 'ask', '.', '问', '--to', 'codex'", out.stdout)


if __name__ == "__main__":
    unittest.main()
