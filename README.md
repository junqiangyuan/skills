# skills

自己开发的 Claude Code skill，一个子目录一个 skill。

```text
skills/
├── bin/check-skill  # 按 STANDARD.md 自动检查
├── STANDARD.md      # 验收标准
├── <skill-name>/
│   ├── SKILL.md
│   └── ...        # 参考文档、脚本、模板
└── README.md
```

## 安装

把某个 skill 目录链接到 `~/.claude/skills/`：

```sh
ln -s "$PWD/<skill-name>" ~/.claude/skills/<skill-name>
```

Codex 从 `~/.agents/skills/` 读取，需要时再链接一份：

```sh
ln -s "$PWD/<skill-name>" ~/.agents/skills/<skill-name>
```

## dispatch

把任务派给本机的 Codex、WorkBuddy 等助手。

- 依赖：Python 3.9+；派给 Codex 等要先把 [agent-cast](https://github.com/KKKKhazix/khazix-skills) 装到 `~/.agents/skills/agent-cast`；派给 WorkBuddy 要 macOS、桌面端和 Xcode 命令行工具。
- 首次使用：`python3 dispatch/dispatch.py wb setup`，再到「系统设置 → 隐私与安全性 → 辅助功能」打开 DispatchSend。改了 `dispatch/sender/` 后要重做一次。
- 用法：见 `dispatch/SKILL.md`。
- 测试：`python3 -I test/test_dispatch.py`

## proxy-debug

排查代理相关的访问故障，不限定客户端或操作系统。

- 用法：`/proxy-debug 浏览器能打开，终端访问同一地址却超时`。
- 依赖：按现场使用系统工具。可选的 `proxy-debug/scripts/dns-probe.py` 需要 macOS 和 Python 3.9+。输出系统解析（`system`）和各 DNS 服务器的应答，`--public` 追加公共 DNS 和 Cloudflare DoH（`doh`）。
- 产物：在对话中说明断点、证据、改动和复测结果，不生成分流模板。
- 旧版分流模板独立保留在 [Mihomo 示例](examples/mihomo/references/strategies.md)。
- 离线测试：`python3 -I test/test_proxy_debug.py`。示例测试需要 Node.js，找到 Mihomo 时也会校验配置。

## share-doc

文档改完后先给用户看，用户同意后用 Lark / 飞书发给同事。

- 依赖：`lark-cli`，并已用用户身份登录，有 `im:message.send_as_user` 权限。
- 用法：输入 `/share-doc`，后面写「改完给我看，没问题就发给某某」。流程见 `share-doc/SKILL.md`。

## taste-doctor

按用户的 taste 检查一个项目还值不值得留，清理过时内容。

- 依赖：`~/.agents/taste` 指向存放标准的目录，里面有 `desk/TASTE.md` 和 `decisions.md`。
- 用法：在项目目录输入 `/taste-doctor`，或 `/taste-doctor <项目路径>`。

## web-style

统一的黑白网页风格：亮色是暖灰底托白面板，暗色参考 Linear。

- 依赖：Chrome 123 或 Safari 17.5 以上（用到 CSS `light-dark()`）。
- 用法：输入 `/web-style`，后面写要做或要改的网页。规则见 `web-style/SKILL.md`，样子见 `web-style/sample.html` 和 `web-style/sample-app.html`。
- 产物：内联了 `web-style/style.css` 的网页。

## 验收

所有 skill 按 [STANDARD.md](STANDARD.md) 验收，包括放在配套工具仓库里的 skill。能自动检查的项目用脚本检查：

```sh
bin/check-skill <仓库目录>
```

## 约定

- 目录名与 `SKILL.md` 里的 `name` 一致，小写加连字符。
- 不写个人路径和个人信息，路径用相对于 skill 目录的写法或环境变量。
- 依赖独立工具的 skill（比如转写、抓取工具）放在工具自己的仓库里，和代码一起版本管理，不放这里。
