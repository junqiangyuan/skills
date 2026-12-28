// Clash Verge Rev 全局扩展脚本：本机直接用订阅节点（macOS / Windows 通用）
// 这是起点，不是成品：先填「按用户情况填」，再删掉用不到的服务和规则。
// 会整体替换订阅自带的分组和规则，只使用订阅里的节点。
function main(config) {
  // ===== 按用户情况填 =====
  // 地区代码见 REGIONS。没有特别要求就留空，跟随「🚀 节点选择」。
  const DEFAULT_REGION = "";
  // 填了地区的服务会单独建组：按顺序固定用第一个可用节点，出口 IP 比较稳定。
  // 例：claude: ["JP", "SG"] 表示先用日本，全挂了再用新加坡。
  const EXITS = { claude: [], chatgpt: [], grok: [], google: [], steam: [] };
  // 不在标准私有网段里的内网，例：["203.0.113.0/24"]
  const EXTRA_LAN = [];

  // ===== 节点归类 =====
  const REGIONS = {
    HK: ["🇭🇰 香港节点", /港|Hong ?Kong|\bHK/i],
    TW: ["🇹🇼 台湾节点", /台湾|台灣|Taiwan|\bTW\b/i],
    JP: ["🇯🇵 日本节点", /日本|Japan|\bJP\b/i],
    SG: ["🇸🇬 新加坡节点", /新加坡|狮城|Singapore|\bSG\b/i],
    KR: ["🇰🇷 韩国节点", /韩国|Korea|\bKR\b/i],
    US: ["🇺🇸 美国节点", /美国|United States|\bUS\b/i],
    EU: ["🇪🇺 欧洲节点", /德国|英国|法国|荷兰|Germany|\bDE\b|\bUK\b/i],
  };
  // 机场常把剩余流量、到期时间做成假节点
  const INFO = /剩余|到期|过期|流量|官网|套餐|重置|expire|traffic/i;
  const nodes = (config.proxies || []).map((p) => p.name).filter((n) => !INFO.test(n));
  if (!nodes.length) throw new Error("订阅里没有直接列出节点（可能用了 proxy-providers），这份模板不适用");

  // 「A 转 B」的出口在 B，所以只看最后一个「转」后面；后面没写地区时看整个名字
  const allRegions = Object.keys(REGIONS);
  const exitName = (name) => {
    const tail = name.split(/[转轉→]/).pop();
    return allRegions.some((c) => REGIONS[c][1].test(tail)) ? tail : name;
  };
  const nodesIn = (code) => {
    if (!REGIONS[code]) throw new Error(`未知的地区代码：${code}`);
    return nodes.filter((n) => REGIONS[code][1].test(exitName(n)));
  };

  // ===== 分组 =====
  const CHECK = {
    url: "https://www.gstatic.com/generate_204",
    timeout: 5000,
    "max-failed-times": 3, // 真实连接连续失败 3 次就重测
    lazy: true,            // 没在用的组不测
  };
  const MAIN = "🚀 节点选择";
  const codes = allRegions.filter((c) => nodesIn(c).length);
  if (DEFAULT_REGION) {
    if (!nodesIn(DEFAULT_REGION).length) throw new Error(`订阅里没有 ${DEFAULT_REGION} 节点`);
    codes.sort((a, b) => (b === DEFAULT_REGION) - (a === DEFAULT_REGION));
  }
  const groups = [
    { name: MAIN, type: "select", proxies: [...codes.map((c) => REGIONS[c][0]), "🚀 手动切换", "DIRECT"] },
    { name: "🚀 手动切换", type: "select", proxies: nodes },
    ...codes.map((c) => ({
      name: REGIONS[c][0], type: "url-test", proxies: nodesIn(c), interval: 3600, tolerance: 300, ...CHECK,
    })),
  ];
  // 返回该服务的规则应指向的分组。健康检查直接测服务本身：有的节点能开网页，却连不上某个 API
  const exit = (key, name, url) => {
    if (!EXITS[key].length) return MAIN;
    const list = [...new Set(EXITS[key].flatMap(nodesIn))];
    // 指定地区没有节点时报错，不悄悄换到别的出口
    if (!list.length) throw new Error(`${name}：订阅里没有 ${EXITS[key].join("、")} 节点`);
    groups.push({ name, type: "fallback", proxies: list, interval: 1800, ...CHECK, url });
    return name;
  };
  const CLAUDE = exit("claude", "🟣 Claude", "https://api.anthropic.com");
  const CHATGPT = exit("chatgpt", "🟢 ChatGPT", "https://chatgpt.com");
  const GROK = exit("grok", "⚫ Grok", "https://grok.com");
  const GOOGLE = exit("google", "🔵 Google", CHECK.url);
  const STEAM = exit("steam", "🎮 Steam", "https://store.steampowered.com");
  config["proxy-groups"] = groups;

  // ===== 内核 =====
  config["find-process-mode"] = "strict"; // 按进程分流要用
  config["tcp-concurrent"] = true;
  config["disable-keep-alive"] = false;
  config["keep-alive-idle"] = 15;         // 减少长连接被中间设备回收
  config["keep-alive-interval"] = 15;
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

  // ===== 规则集 =====
  const mrs = (name, file, behavior = "domain") => ({
    type: "http", behavior, format: "mrs", interval: 86400, proxy: MAIN,
    url: `https://raw.githubusercontent.com/MetaCubeX/meta-rules-dat/meta/geo/${file}.mrs`,
    path: `./ruleset/${name}.mrs`,
  });
  config["rule-providers"] = {
    // 前两个被 dns_config.yaml 引用，改名要一起改
    private_domain: mrs("private_domain", "geosite/private"),
    cn_domain: mrs("cn_domain", "geosite/cn"),
    cn_ip: mrs("cn_ip", "geoip/cn", "ipcidr"),
    anthropic: mrs("anthropic", "geosite/anthropic"),
    openai: mrs("openai", "geosite/openai"),
    google: mrs("google", "geosite/google"),
    google_gemini: mrs("google_gemini", "geosite/google-gemini"),
    youtube: mrs("youtube", "geosite/youtube"),
    steam: mrs("steam", "geosite/steam"),
    steam_cn: mrs("steam_cn", "geosite/steam@cn"),
  };

  // ===== 规则：从上到下，先命中先生效 =====
  config.rules = [
    // 局域网和内网
    ...[...EXTRA_LAN, "127.0.0.0/8", "10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16"]
      .map((cidr) => `IP-CIDR,${cidr},DIRECT,no-resolve`),
    "RULE-SET,private_domain,DIRECT",

    // 游戏和下载工具按进程直连，排在域名规则前面
    "PROCESS-PATH-REGEX,(?i)steamapps.common,DIRECT",
    "PROCESS-PATH-REGEX,(?i)(wegame|英雄联盟|league of legends|腾讯游戏|tencent games),DIRECT",
    "PROCESS-NAME-REGEX,(?i)^(thunder|baidunetdisk|aria2c|qbittorrent)(\\.exe)?$,DIRECT",

    // Steam：国内下载 CDN 直连，必须在 steam 前面
    "RULE-SET,steam_cn,DIRECT",
    `RULE-SET,steam,${STEAM}`,

    // 拦截 QUIC，浏览器会退回 TCP
    "AND,((NETWORK,UDP),(DST-PORT,443)),REJECT",

    // AI 平台。DOMAIN-SUFFIX 保证规则集还没下载好时也能用
    `RULE-SET,anthropic,${CLAUDE}`,
    `DOMAIN-SUFFIX,anthropic.com,${CLAUDE}`,
    `DOMAIN-SUFFIX,claude.ai,${CLAUDE}`,
    `DOMAIN-SUFFIX,claude.com,${CLAUDE}`,
    `RULE-SET,openai,${CHATGPT}`,
    `DOMAIN-SUFFIX,openai.com,${CHATGPT}`,
    `DOMAIN-SUFFIX,chatgpt.com,${CHATGPT}`,
    `DOMAIN-SUFFIX,grok.com,${GROK}`,
    `DOMAIN-SUFFIX,x.ai,${GROK}`,
    "DOMAIN-SUFFIX,deepseek.com,DIRECT",

    // Google
    `RULE-SET,google_gemini,${GOOGLE}`,
    `RULE-SET,youtube,${GOOGLE}`,
    `RULE-SET,google,${GOOGLE}`,

    // 国内直连，其余走默认出口
    "RULE-SET,cn_domain,DIRECT",
    "RULE-SET,cn_ip,DIRECT",
    `MATCH,${MAIN}`,
  ];
  return config;
}
