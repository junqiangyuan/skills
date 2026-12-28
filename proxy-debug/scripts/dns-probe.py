#!/usr/bin/env python3
"""对比 macOS 系统解析和绑定非 utun 网卡的 DNS 查询。

默认查询 DHCP 下发的服务器，指定服务器则替换默认列表。
绑网卡不保证绕过透明代理。aa 表示应答带权威标志。
"""
import argparse
import json
import random
import re
import socket
import struct
import subprocess
import sys
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

IP_BOUND_IF = 25  # macOS <netinet/in.h>
DOH_URL = "https://cloudflare-dns.com/dns-query"
FAKE_IP = ("198.18.", "198.19.")
PUBLIC_SERVERS = ["223.5.5.5", "119.29.29.29", "8.8.8.8", "1.1.1.1"]


def parse_iface(routes):
    """从 netstat -rn 的输出里找默认路由所在的物理网卡。"""
    for line in routes.splitlines():
        f = line.split()
        if len(f) >= 4 and f[0] == "default" and not f[3].startswith("utun"):
            return f[3]
    return None


def parse_dhcp_dns(packet):
    """从 ipconfig getpacket 的输出里取 DHCP 下发的 DNS。"""
    m = re.search(r"domain_name_server \(ip_mult\): \{([^}]*)\}", packet)
    return [x.strip() for x in m.group(1).split(",") if x.strip()] if m else []


def run(*cmd):
    return subprocess.run(cmd, capture_output=True, text=True).stdout


def build_query(name, qtype):
    tid = random.randint(0, 65535)
    pkt = struct.pack(">HHHHHH", tid, 0x0100, 1, 0, 0, 0)
    for part in name.rstrip(".").split("."):
        pkt += bytes([len(part)]) + part.encode()
    return pkt + b"\x00" + struct.pack(">HH", qtype, 1)


def skip_name(d, i):
    while True:
        if d[i] & 0xC0 == 0xC0:
            return i + 2
        if d[i] == 0:
            return i + 1
        i += d[i] + 1


def read_name(d, i):
    """读域名，跟随压缩指针；跳数有上限，防止伪造应答里的指针成环。"""
    labels, jumps = [], 0
    while d[i]:
        if d[i] & 0xC0 == 0xC0:
            jumps += 1
            if jumps > 20:
                raise ValueError("压缩指针过多")
            i = struct.unpack(">H", d[i:i + 2])[0] & 0x3FFF
            continue
        labels.append(d[i + 1:i + 1 + d[i]].decode("ascii", "replace"))
        i += d[i] + 1
    return ".".join(labels)


def parse(d):
    flags, _, an = struct.unpack(">HHH", d[2:8])
    rcode = flags & 0xF
    i = skip_name(d, 12) + 4
    answers = []
    for _ in range(an):
        i = skip_name(d, i)
        t, _, _, l = struct.unpack(">HHIH", d[i:i + 10])
        i += 10
        start, rd = i, d[i:i + l]
        i += l
        if t == 1:
            answers.append(socket.inet_ntoa(rd))
        elif t == 28:
            answers.append(socket.inet_ntop(socket.AF_INET6, rd))
        elif t == 5:
            answers.append("CNAME→" + read_name(d, start))
    tag = ("aa" if flags & 0x0400 else "--") + ("" if rcode == 0 else f" rcode={rcode}")
    return tag, answers


def query(server, name, iface, qtype=1):
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.setsockopt(socket.IPPROTO_IP, IP_BOUND_IF, socket.if_nametoindex(iface))
    s.settimeout(3)
    s.sendto(build_query(name, qtype), (server, 53))
    replies = []
    try:
        while True:
            d, _ = s.recvfrom(4096)
            replies.append(parse(d))
            s.settimeout(1)
    except socket.timeout:
        pass
    finally:
        s.close()
    return replies or "timeout"


def system_lookup(name):
    try:
        infos = socket.getaddrinfo(name, 443, socket.AF_INET, socket.SOCK_STREAM)
        return sorted({x[4][0] for x in infos})
    except socket.gaierror as e:
        return f"解析失败（{e.strerror}）"


def parse_doh(data):
    out = []
    for a in data.get("Answer") or []:
        if a["type"] == 1:
            out.append(a["data"])
        elif a["type"] == 5:
            out.append("CNAME→" + a["data"].rstrip("."))
    return out


def doh_lookup(name):
    url = DOH_URL + "?" + urllib.parse.urlencode({"name": name, "type": "A"})
    req = urllib.request.Request(url, headers={"accept": "application/dns-json", "user-agent": "dns-probe"})
    try:
        with urllib.request.urlopen(req, timeout=8) as r:
            return parse_doh(json.load(r))
    except (OSError, ValueError) as e:
        return f"查询失败（{e}）"


def ips(answers):
    """只留 IP；查询失败时 answers 是说明文字，返回 None。"""
    if isinstance(answers, str):
        return None
    return {a for a in answers if not a.startswith("CNAME")}


def hint(system, doh):
    s, d = ips(system), ips(doh)
    if d is not None and not d:
        return "这次 DoH 查询未取得 A 记录，不能据此判定域名缺记录"
    if not s or not d or any(ip.startswith(FAKE_IP) for ip in s):
        return None
    if not s & d:
        return ("系统解析和 DoH 的 IP 完全不同：核对浏览器实际使用的「安全 DNS」，"
                "CDN 按地区返回不同 IP 也会这样，要结合现象判断")
    return None


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("name", metavar="域名")
    parser.add_argument("servers", nargs="*", metavar="DNS服务器")
    parser.add_argument("--public", action="store_true", help="追加公共 DNS 和 Cloudflare DoH，仅用于公开域名")
    args = parser.parse_args(argv)
    name = args.name
    if sys.platform != "darwin":
        sys.exit("只支持 macOS，其他系统请用系统自带的 DNS 查询命令")
    iface = parse_iface(run("/usr/sbin/netstat", "-rn", "-f", "inet"))
    if not iface:
        sys.exit("没找到默认路由所在的物理网卡")
    dhcp = parse_dhcp_dns(run("/usr/sbin/ipconfig", "getpacket", iface))
    servers = list(dict.fromkeys((args.servers or dhcp) + (PUBLIC_SERVERS if args.public else [])))
    print(f"网卡 {iface}，DHCP 下发的 DNS：{', '.join(dhcp) or '没有'}")
    with ThreadPoolExecutor(len(servers) + 2) as pool:
        system = pool.submit(system_lookup, name)
        doh = pool.submit(doh_lookup, name) if args.public else None
        for srv, res in zip(servers, pool.map(lambda s: query(s, name, iface), servers)):
            print(f"{srv:16} {name:30} {res}")
        system = system.result()
    print(f"{'system':16} {name:30} {system}")
    if doh is None:
        return
    doh = doh.result()
    print(f"{'doh':16} {name:30} {doh}")
    msg = hint(system, doh)
    if msg:
        print(f"提示：{msg}")


if __name__ == "__main__":
    main()
