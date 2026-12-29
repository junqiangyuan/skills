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

## polish

用 `/polish [评审重点]` 对刚完成的初稿做一次[独立评审和修订](skills/polish/SKILL.md)。仅手动触发。

- 离线测试用 `python3 -I test/test_polish.py`，不调用真实模型。
- 真实评测需要 Bash、Python 3、`uuidgen` 和已配置的 Claude Code。运行 `skills/polish/evals/run.sh <结果目录> [用例名...]` 会消耗模型用量。省略用例名时并行跑全部用例。每个用例的 `work/`、`turn*.jsonl` 和 `turn*.err` 放在结果目录下。任一用例执行失败、缺少最终结果或报告错误时，脚本汇总后以非零状态退出。
- 脚本读取 `${CLAUDE_CONFIG_DIR:-$HOME/.claude}/settings.json`。文件可省略，存在时须是合法 JSON 对象。模型优先使用终端的 `ANTHROPIC_MODEL`，其次使用文件的 `model`，否则由 Claude CLI 按环境选择。
- 终端只要设置了网关地址、认证、请求头或云服务选择变量，就整组使用终端配置。需要自定义网关时，请把地址和凭证放在同一处。终端未设置这组变量时，脚本从文件的 `env` 读取。评测不加载个人插件和 hook。

## proxy-debug

[排查代理相关的访问故障](skills/proxy-debug/SKILL.md)，不限定客户端或操作系统。

- 用法：`/proxy-debug 浏览器能打开，终端访问同一地址却超时`。
- 依赖：按现场使用系统工具。可选的 `skills/proxy-debug/scripts/dns-probe.py` 需要 macOS 和 Python 3.9+。输出系统解析（`system`）和各 DNS 服务器的应答，`--public` 追加公共 DNS 和 Cloudflare DoH（`doh`）。
- 产物：在对话中说明断点、证据、改动和复测结果，不生成分流模板。
- 旧版分流模板独立保留在 [Mihomo 示例](examples/mihomo/references/strategies.md)。
- 离线测试：`python3 -I test/test_proxy_debug.py`。示例测试需要 Node.js，找到 Mihomo 时也会校验配置。
