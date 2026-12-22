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

## 验收

所有 skill 按 [STANDARD.md](STANDARD.md) 验收，包括放在配套工具仓库里的 skill。能自动检查的项目用脚本检查：

```sh
bin/check-skill <仓库目录>
```

## 约定

- 目录名与 `SKILL.md` 里的 `name` 一致，小写加连字符。
- 不写个人路径和个人信息，路径用相对于 skill 目录的写法或环境变量。
- 依赖独立工具的 skill（比如转写、抓取工具）放在工具自己的仓库里，和代码一起版本管理，不放这里。
