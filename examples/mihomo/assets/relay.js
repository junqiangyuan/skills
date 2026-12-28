// Clash Verge Rev 全局扩展脚本：海外流量交给局域网里另一台跑 Clash 的电脑
// 本机只决定「哪些直连」，选节点和按服务分流都在中转机上做。
// 中转机要打开「局域网连接」，并在路由器上固定它的 IP。
function main(config) {
  // ===== 按用户情况填 =====
  const RELAY = { server: "", port: 0 }; // 中转机的局域网 IP 和混合端口
  // 中转机连不上时，用本机订阅里匹配的节点兜底；默认全部节点
  const BACKUP = /./;

  if (!RELAY.server || !RELAY.port) throw new Error("先填中转机的 server 和 port");
  const INFO = /剩余|到期|过期|流量|官网|套餐|重置|expire|traffic/i;
  const own = (config.proxies || []).filter((p) => p.name !== "🏠 中转");
  const backup = own.map((p) => p.name).filter((n) => !INFO.test(n) && BACKUP.test(n));

  config.proxies = [{ name: "🏠 中转", type: "socks5", udp: true, ...RELAY }, ...own];
  config["proxy-groups"] = [
    {
      // 测的是「中转机还在不在」，所以用一个它会直连的国内网址，和它当前选的节点无关
      name: "🚀 出口", type: "fallback",
      proxies: ["🏠 中转", ...(backup.length ? ["🆘 本机兜底"] : [])],
      url: "https://www.baidu.com", interval: 120, timeout: 3000, "max-failed-times": 2, lazy: false,
    },
    ...(backup.length ? [{
      name: "🆘 本机兜底", type: "url-test", proxies: backup,
      url: "https://www.gstatic.com/generate_204", interval: 3600, tolerance: 300, lazy: true,
    }] : []),
  ];

  config["find-process-mode"] = "strict";
  config["tcp-concurrent"] = true;
  // 必须开：嗅探出域名再转发，中转机才能按域名分流
  config.sniffer = {
    enable: true,
    "parse-pure-ip": true,
    "override-destination": true,
    sniff: {
      HTTP: { ports: [80, "8080-8880"] },
      TLS: { ports: [443, 8443] },
      QUIC: { ports: [443, 8443] },
    },
    "skip-domain": ["Mijia Cloud", "+.push.apple.com", "+.icloud.com"],
  };

  const mrs = (name, file, behavior = "domain") => ({
    type: "http", behavior, format: "mrs", interval: 86400, proxy: "🚀 出口",
    url: `https://raw.githubusercontent.com/MetaCubeX/meta-rules-dat/meta/geo/${file}.mrs`,
    path: `./ruleset/${name}.mrs`,
  });
  config["rule-providers"] = {
    // 前两个被 dns_config.yaml 引用，改名要一起改
    private_domain: mrs("private_domain", "geosite/private"),
    cn_domain: mrs("cn_domain", "geosite/cn"),
    cn_ip: mrs("cn_ip", "geoip/cn", "ipcidr"),
    steam_cn: mrs("steam_cn", "geosite/steam@cn"),
  };

  config.rules = [
    ...["127.0.0.0/8", "10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16"]
      .map((cidr) => `IP-CIDR,${cidr},DIRECT,no-resolve`),
    "RULE-SET,private_domain,DIRECT",
    // 按进程的规则只能写在本机：中转机看不到这台电脑的进程
    "PROCESS-PATH-REGEX,(?i)steamapps.common,DIRECT",
    "PROCESS-PATH-REGEX,(?i)(wegame|英雄联盟|league of legends|腾讯游戏|tencent games),DIRECT",
    "PROCESS-NAME-REGEX,(?i)^(thunder|baidunetdisk|aria2c|qbittorrent)(\\.exe)?$,DIRECT",
    "RULE-SET,steam_cn,DIRECT",
    "AND,((NETWORK,UDP),(DST-PORT,443)),REJECT",
    "RULE-SET,cn_domain,DIRECT",
    "RULE-SET,cn_ip,DIRECT",
    "MATCH,🚀 出口",
  ];
  return config;
}
