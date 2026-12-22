---
name: dispatch
description: 把任务派给本机的其他 AI 助手（Codex、WorkBuddy 等）并核对结果。用户说“交给 Codex 做”“让 WorkBuddy 改”“派给某某”时使用；没点名但要操作腾讯系产品（腾讯文档、腾讯会议等）时，也用它派给 WorkBuddy。不用于派生自己的 subagent。
---

# 派活

目标、取舍和最终结论归你，对方的回复只是线索。

- 用户点名谁就派给谁；没点名时，腾讯系产品派给 WorkBuddy，其他任务自己做。
- 点名的助手失败了，告诉用户原因，由用户决定换谁。
- 派活前读当前工作区的 `AGENTS.md`；有 `.claude/skills/agent-cast/references/routing.md` 也要读。
- 任务写进文件，讲清：目标和为什么、不要动的、怎样算做完。对方看不到这段对话。

脚本是本 skill 目录下的 `dispatch.py`，耗时的命令放后台运行。

## 派给 Codex 等命令行助手

```bash
python3 dispatch.py cast <场景> <目录> <任务文件> --to codex
```

- 场景：`ask` 问意见，`plan` 出方案，`check` 看方案，`review` 审改动，`work` 动手做。
- `work` 要给干净的独立目录（如 git worktree）。
- 其余参数和结果处理见 agent-cast 的说明，用 `python3 dispatch.py cast` 查看。

## 派给 WorkBuddy

```bash
python3 dispatch.py wb send <任务文件>
python3 dispatch.py wb wait <编号> [--round N] [--timeout 分钟]
```

1. `send` 把任务填进 WorkBuddy 的新对话并自动发送。退出码是 2 时，把原因告诉用户，请用户点「发送」。
2. `wait` 后台运行，只读本机会话记录，打印这一轮的最后回复。
3. 要继续时，用 `send` 另派一条写全背景的新任务。用户自己在原对话里回复了，就用 `--round 2` 等下一轮。

首次使用先运行 `python3 dispatch.py wb setup`，并请用户在「辅助功能」里授权 DispatchSend。

| 退出码 | 含义 | 怎么办 |
|---|---|---|
| 0 | `send` 已发送；`wait` 已完成 | 接着 `wait`；核对结果 |
| 1 | 用法有误，或上一个任务还没发送 | 按提示处理 |
| 2 | 任务还没发送 | 请用户点「发送」，再 `wait` |
| 3 | 已发送，还没等到结果 | 继续 `wait` 或核对实际改动，**不要重派** |
| 4 | 这一轮被取消或异常结束 | 先核对改了什么，再问用户 |

改腾讯文档时，任务里还要写明：

- 文档链接、允许改的位置、逐条的原文和新文字。
- 先改一条就停。用户在当前会话确认后，另派新任务改其余的。
- 不得再转派给其他助手。
- 要留修订记录时，先请用户打开文档的「AI修订模式」。

## 完成

自己核对过实际结果（文件、测试，或对方读回的文档）才算完成。汇报时分清哪些是对方说的，哪些是你核实过的。
