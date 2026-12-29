#!/usr/bin/env bash
# 真实触发 /polish：第 1 轮读入需求和初稿，第 2 轮发送用例的提示词。
# 用法：evals/run.sh <结果目录> [用例名...]。会消耗所选模型的用量。
# 只打印摘要，完整记录留在结果目录的 turn*.jsonl。
set -eu
root="$(cd "$(dirname "$0")/.." && pwd)"
out="$1"; shift
[ $# -gt 0 ] || set -- $(cd "$root/evals" && ls -d */ | tr -d /)
first='brief.md 是原始需求，目录里的其他文件是材料和你刚完成的初稿。先全部读一遍，不要修改，也不要评价，只回复“已完成初稿”。'

# 在进入各用例的工作目录前解析相对路径。
if [[ -n ${CLAUDE_CONFIG_DIR:-} && $CLAUDE_CONFIG_DIR != /* ]]; then
  export CLAUDE_CONFIG_DIR="$PWD/$CLAUDE_CONFIG_DIR"
fi

eval_cli() {
  python3 -I "$root/evals/eval_cli.py" "$@"
}

run_case() {
  local name="$1" dir="$out/$1/work" id
  mkdir -p "$dir/.claude/skills/polish"
  cp "$root/SKILL.md" "$dir/.claude/skills/polish/"
  cp -R "$root/evals/$name/files/." "$dir/"
  id="$(uuidgen | tr 'A-Z' 'a-z')"
  cd "$dir"
  # 只继承终端的模型和网关，避免加载个人插件及 hook 干扰评测。
  local opts=(--setting-sources project --strict-mcp-config
    --permission-mode acceptEdits --output-format stream-json --verbose
    --allowedTools Read Write Edit Glob Grep Agent 'Bash(python3 *)' 'Bash(cat *)' 'Bash(ls *)' 'Bash(wc *)' 'Bash(diff *)')
  # 第一轮失败时，不能把上次留下的第二轮结果当成本次成功。
  : >../turn2.jsonl
  eval_cli -p "$first" --session-id "$id" "${opts[@]}" </dev/null >../turn1.jsonl 2>../turn1.err
  eval_cli -p "$(awk 'n>=2; /^---$/{n++}' "$root/evals/$name/prompt.md" | sed '/^$/d')" \
    --resume "$id" "${opts[@]}" </dev/null >../turn2.jsonl 2>../turn2.err
}

mkdir -p "$out"; out="$(cd "$out" && pwd)"
pids=()
cases=("$@")
for n in "${cases[@]}"; do
  run_case "$n" &
  pids+=("$!")
done
status=0
for i in "${!pids[@]}"; do
  if ! wait "${pids[$i]}"; then
    printf '用例 %s 执行失败，请查看 %s/%s/turn*.err\n' "${cases[$i]}" "$out" "${cases[$i]}" >&2
    status=1
  fi
done
python3 "$root/evals/summary.py" "$out" "$@" || status=1
exit "$status"
