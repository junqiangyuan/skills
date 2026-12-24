---
name: dispatch
description: 把任务派给本机的 Codex、WorkBuddy 等 AI 助手，并核对结果。仅在用户明确要求时使用。
argument-hint: "[派给谁，做什么]"
disable-model-invocation: true
---

# 派活

把 $ARGUMENTS 写成对方不看这段对话也能做的任务文件，派出去，再亲自核对实际结果。对方说做完了不算完成。点名的助手失败了，由用户决定换谁。

脚本在本 skill 目录下。等结果的命令放后台运行，出错时按它的提示处理。

```bash
# Codex 等命令行助手。场景：ask、plan、check（看方案）、review（审改动）、work（动手做）
python3 dispatch.py cast <场景> <目录> <任务文件> --to codex

# WorkBuddy
python3 dispatch.py wb send <任务文件>
python3 dispatch.py wb wait <编号>
```

WorkBuddy 每次 `send` 都是新对话，后续任务要重新写全背景。
