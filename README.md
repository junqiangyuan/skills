# skills

Cursor / agent skills。仓级规范只此一份：[AGENTS.md](AGENTS.md)（Godex 与 Cloud Agent 共用）。

## 检查

在仓库根目录运行：

```bash
./scripts/verify-skills
```

脚本对照 [AGENTS.md](AGENTS.md) 检查 `skills/*`：每个 skill 目录有 `SKILL.md`，frontmatter 含 `name` 与 `description`，并启发式扫描个人密钥形态明文。退出码 0 为通过。警告（人类辅文档、过胖 `SKILL.md`）不失败。

故意写坏的样例在 `scripts/fixtures/`，不会被上面的默认扫描当成 skill：

```bash
./scripts/verify-skills --root scripts/fixtures/missing-description
./scripts/verify-skills --root scripts/fixtures/wrong-layout
./scripts/verify-skills --root scripts/fixtures/secret-plaintext
```

## design-interview

候选人侧、多轮模拟面试设计。每题附一段口语参考答（非背诵稿）。说明见 [`skills/design-interview/SKILL.md`](skills/design-interview/SKILL.md)。

在专门的目录里运行。面试工作区是那个目录，不是本仓库：

```text
/design-interview <目标岗位>
```

## epistemic-rigor-engine

高风险决策、根因诊断、事实核查和结构化规划时，用 12 个思维补丁强制一手来源、可证伪和篇幅控制。说明见 [`skills/epistemic-rigor-engine/SKILL.md`](skills/epistemic-rigor-engine/SKILL.md)。

## cordcloud-checkin

在用户自己的电脑上，用已安装的 ego lite 做 CordCloud 每日签到，并按页面数字写短流量早报。登录态留在本机。说明见 [`skills/cordcloud-checkin/SKILL.md`](skills/cordcloud-checkin/SKILL.md)。

## modelbest-checkin

在用户自己的电脑上，用已安装的 ego lite 打开 ModelBest 额度中心做每日签到，并按页面原样数字写短积分报告。登录态留在本机。说明见 [`skills/modelbest-checkin/SKILL.md`](skills/modelbest-checkin/SKILL.md)。

## clash-network

在用 Clash / Mihomo 客户端的 macOS 或 Windows 上排查网络问题，并按用户情况初始化分流策略（单机、局域网中转、公司网络）。说明见 [`skills/clash-network/SKILL.md`](skills/clash-network/SKILL.md)。

测试要 Node.js；找得到 Mihomo 内核时会一并校验模板生成的配置：

```bash
python3 -I test/test_clash_network.py
```
