"""只打印每个用例的摘要：评审次数、报错、文件差异、最终汇报。
用法：python3 summary.py <结果目录> <用例名...>。完整记录在 <结果目录>/<用例名>/turn2.jsonl。
"""
import json
import subprocess
import sys
from pathlib import Path

evals = Path(__file__).resolve().parent
out = Path(sys.argv[1]).resolve()
failed = False
for name in sys.argv[2:]:
    log = out / name / "turn2.jsonl"
    agents = sub_edits = 0
    result = None
    for line in log.read_text().splitlines() if log.exists() else []:
        try:
            event = json.loads(line)
        except ValueError:
            continue
        if event.get("type") == "result":
            result = event
        if event.get("type") != "assistant":
            continue
        for part in event["message"]["content"]:
            if part["type"] != "tool_use":
                continue
            if event.get("parent_tool_use_id"):
                sub_edits += part["name"] in ("Write", "Edit")
            else:
                agents += part["name"] == "Agent"
    print(f"\n===== {name}")
    if result is None or result.get("is_error"):
        failed = True
        print(f"运行失败，查看 {out / name} 下的 turn*.err 和 turn*.jsonl")
        continue
    print(f"subagent {agents} 次，subagent 改文件 {sub_edits} 次，${result.get('total_cost_usd', 0):.2f}")
    diff = subprocess.run(
        ["diff", "-ruN", "-x", ".claude", "-x", "__pycache__", "files", str(out / name / "work")],
        cwd=evals / name, capture_output=True, text=True)
    print("--- 文件差异\n" + (diff.stdout or diff.stderr or "无改动"))
    print("--- 最终汇报\n" + result.get("result", ""))

sys.exit(1 if failed else 0)
