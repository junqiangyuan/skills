#!/usr/bin/env python3
"""派活给本机的其他 AI 助手。

  dispatch.py cast <场景> <目录> <任务> --to <成员> [agent-cast 的其他参数]
  dispatch.py wb setup                     编译并安装自动发送小程序（仅 macOS），只需一次
  dispatch.py wb send <任务文件> [--force]
  dispatch.py wb wait <编号> [--round N] [--timeout 分钟]

退出码（wb）：0 send 已发送、wait 已完成；1 用法有误或被拦下；2 任务还没发送；3 已发送、结果未知；4 这一轮没有正常结束。
环境变量：AGENT_CAST_PY、WORKBUDDY_HOME、DISPATCH_STATE、DISPATCH_OPEN（打开链接的命令）、
DISPATCH_SENDER（自动发送小程序的位置）。
"""
import fcntl
import json
import os
import plistlib
import shutil
import subprocess
import sys
import tempfile
import time
import uuid
from pathlib import Path
from urllib.parse import quote

PROMPT_LIMIT = 8000  # WorkBuddy 任务链接的 prompt 上限，超出会被截断
POLL_SECONDS = 2
CONFIRM_SECONDS = 20
SENDER_SECONDS = 60  # 要大于 sender/main.swift 里的 deadline
SENDER_ID = "local.dispatch.send"
WHY_NOT_SENT = {
    "not-installed": "没装自动发送小程序，先运行 wb setup",
    "no-permission": "还没授权：系统设置 → 隐私与安全性 → 辅助功能 → 打开 DispatchSend。开关已打开仍报这个，就删掉它再重新添加",
    "not-running": "WorkBuddy 没有运行",
    "no-match": "没找到内容与任务一致的输入框",
    "not-focused": "输入框没有拿到焦点",
    "not-sent": "按了回车但没发出去，检查 WorkBuddy 的发送快捷键是不是 Enter",
    "no-result": "自动发送小程序没有返回结果",
    "sent": "会话记录里没找到任务",
}


class Stop(Exception):
    def __init__(self, message, code=1):
        super().__init__(message)
        self.code = code


def env_path(name, default):
    return Path(os.environ.get(name) or default).expanduser()


def state_dir():
    return env_path("DISPATCH_STATE", "~/.local/state/dispatch")


def take_option(args, name, default):
    if name not in args:
        return default
    i = args.index(name)
    if i + 1 >= len(args):
        raise Stop(f"{name} 后面缺少值")
    value = args[i + 1]
    del args[i:i + 2]
    return value


def take_number(args, name, default, kind):
    raw = take_option(args, name, default)
    try:
        value = kind(raw)
    except ValueError:
        raise Stop(f"{name} 要写数字：{raw}")
    if not 0 < value < float("inf"):
        raise Stop(f"{name} 要大于 0")
    return value


# ---------- agent-cast ----------
def cast(args):
    script = env_path("AGENT_CAST_PY", "~/.agents/skills/agent-cast/cast.py")
    if not script.is_file():
        raise Stop(f"找不到 agent-cast：{script}")
    if args and "--to" not in args:
        raise Stop("要用 --to 写明派给谁，不使用默认顺位")
    command = [sys.executable, str(script)] + (["run", *args] if args else [])
    return subprocess.run(command).returncode


# ---------- WorkBuddy ----------
def text_of(record):
    return "\n".join(
        block["text"]
        for block in record.get("content") or []
        if isinstance(block, dict) and isinstance(block.get("text"), str)
    )


def read_records(path):
    """逐行读取；最后一行可能还没写完，跳过。"""
    with open(path, encoding="utf-8", errors="replace") as f:
        for line in f:
            try:
                record = json.loads(line)
            except ValueError:
                continue
            if isinstance(record, dict):
                yield record


def rounds_in(records, marker):
    """带编号的用户消息之后，每个结束标记算一轮：[(stopReason, 最后回复)]。没找到编号返回 None。"""
    rounds, answer = None, ""
    for record in records:
        kind = record.get("type")
        if rounds is None:
            if kind == "message" and record.get("role") == "user" and marker in text_of(record):
                rounds = []
        elif kind == "message" and record.get("role") == "assistant":
            answer = text_of(record).strip() or answer
        elif kind == "acp-terminal-state":
            rounds.append((record.get("stopReason"), answer))
            answer = ""
    return rounds


def find_rounds(job):
    root = env_path("WORKBUDDY_HOME", "~/.workbuddy") / "projects"
    for path in root.glob("*/*.jsonl"):
        try:
            if path.stat().st_mtime < job["at"] - 5:
                continue
            rounds = rounds_in(read_records(path), job["marker"])
        except OSError:
            continue
        if rounds is not None:
            return rounds
    return None


def load_job(job_id):
    path = state_dir() / f"{job_id}.json"
    if not job_id.isalnum() or not path.is_file():
        raise Stop(f"没有编号为 {job_id} 的任务")
    return json.loads(path.read_text(encoding="utf-8"))


def build_prompt(marker, path, task):
    prompt = f"{marker}\n任务原文：{path}\n\n{task}"
    if len(prompt.encode("utf-16-le")) // 2 <= PROMPT_LIMIT:
        return prompt
    return f"{marker}\n请先完整阅读任务文件，再照它执行：{path}\n读不到这个文件就停下来告诉我。"


def sender_app():
    return env_path("DISPATCH_SENDER", "~/Applications/DispatchSend.app")


def run_sender(prompt=None):
    """运行自动发送小程序，返回它的状态；不给 prompt 就只查权限。"""
    app = sender_app()
    if not app.exists():
        return "not-installed"
    with tempfile.TemporaryDirectory() as tmp:
        task, result = Path(tmp) / "task", Path(tmp) / "result"
        if prompt is not None:
            task.write_text(prompt, encoding="utf-8")
        # 用 open 启动，辅助功能权限才算在小程序自己头上，而不是终端。
        command = ["open", "-W", "-n", str(app), "--args"] if app.suffix == ".app" else [str(app)]
        try:
            end = time.time() + SENDER_SECONDS
            subprocess.run([*command, "--check" if prompt is None else str(task), str(result)],
                           timeout=SENDER_SECONDS, stderr=subprocess.DEVNULL)
            while app.suffix == ".app" and not result.exists() and time.time() < end:
                time.sleep(0.2)  # 小程序退出太快或太慢时，open -W 可能提前返回
            return result.read_text(encoding="utf-8")
        except (OSError, subprocess.TimeoutExpired):
            return "no-result"


def wb_setup(args):
    if args:
        raise Stop("用法：wb setup")
    if sys.platform != "darwin" or not shutil.which("swiftc"):
        raise Stop("自动发送只支持装了 Xcode 命令行工具的 macOS")
    app = sender_app()
    binary = app / "Contents" / "MacOS" / "DispatchSend"
    binary.parent.mkdir(parents=True, exist_ok=True)
    source = Path(__file__).resolve().parent / "sender" / "main.swift"
    with open(app / "Contents" / "Info.plist", "wb") as f:
        plistlib.dump({"CFBundleIdentifier": SENDER_ID, "CFBundleName": "DispatchSend", "CFBundleExecutable": "DispatchSend",
                       "CFBundlePackageType": "APPL", "LSUIElement": True}, f)
    # hardened runtime：防止别的程序注入进来借用辅助功能权限。
    for command in (["swiftc", "-O", str(source), "-o", str(binary)], ["codesign", "--force", "--options", "runtime", "--sign", "-", str(app)]):
        if subprocess.run(command).returncode != 0:
            raise Stop(f"安装失败：{command[0]}")
    print(f"已安装：{app}")
    status = run_sender()
    if status != "ok":
        raise Stop(WHY_NOT_SENT.get(status, status), 2)
    print("已授权，可以自动发送。")
    return 0


def wb_send(args):
    folder = state_dir()
    folder.mkdir(parents=True, exist_ok=True)
    with open(folder / "lock", "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)  # 同时派活会互相覆盖输入框
        return send_locked(args, folder)


def send_locked(args, folder):
    force = "--force" in args
    args = [a for a in args if a != "--force"]
    if len(args) != 1:
        raise Stop("用法：wb send <任务文件> [--force]")
    path = Path(args[0]).expanduser().resolve()
    if not path.is_file():
        raise Stop(f"找不到任务文件：{path}")
    task = path.read_text(encoding="utf-8").strip()
    if not task:
        raise Stop("任务文件是空的")

    latest = folder / "latest"
    last_id = latest.read_text(encoding="utf-8").strip() if latest.is_file() else ""
    if last_id and (folder / f"{last_id}.json").is_file() and not force and find_rounds(load_job(last_id)) is None:
        raise Stop(f"上一个任务 {last_id} 还没发送，新任务会把它覆盖。确认不要了就加 --force")

    job_id = uuid.uuid4().hex[:8]
    job = {"id": job_id, "marker": f"[dispatch:{job_id}]", "at": time.time(), "task": str(path)}
    prompt = build_prompt(job["marker"], path, task)
    url = f"workbuddy://task?action=start&prompt={quote(prompt, safe='')}"
    opener = os.environ.get("DISPATCH_OPEN") or "open"
    if subprocess.run([opener, url]).returncode != 0:
        raise Stop("打不开 WorkBuddy 的任务链接，确认桌面端已安装")
    (folder / f"{job_id}.json").write_text(json.dumps(job, ensure_ascii=False), encoding="utf-8")
    latest.write_text(job_id, encoding="utf-8")
    print(f"编号：{job_id}")
    status = run_sender(prompt)
    pressed = status in ("sent", "not-sent", "no-result")  # 可能已经发出，等会话记录确认
    deadline = time.time() + (CONFIRM_SECONDS if pressed else 0)
    while find_rounds(job) is None:
        if time.time() >= deadline:
            why = WHY_NOT_SENT.get(status, status)
            raise Stop(f"没有自动发送：{why}。请用户到 WorkBuddy 里看，还在输入框里就点「发送」。", 2)
        time.sleep(1)
    print("已自动发送。")
    return 0


def wb_wait(args):
    round_no = take_number(args, "--round", "1", int)
    minutes = take_number(args, "--timeout", "30", float)
    if len(args) != 1:
        raise Stop("用法：wb wait <编号> [--round N] [--timeout 分钟]")
    job = load_job(args[0])
    deadline = time.time() + minutes * 60
    while True:
        rounds = find_rounds(job)
        if rounds is not None and len(rounds) >= round_no:
            reason, answer = rounds[round_no - 1]
            if reason != "end_turn":
                raise Stop(f"第 {round_no} 轮没有正常结束（{reason}）。最后回复：\n{answer or '无'}", 4)
            if not answer:
                raise Stop("这一轮结束了，但没读到回复，请到 WorkBuddy 里看", 4)
            print(answer)
            return 0
        if time.time() >= deadline:
            if rounds is None:
                raise Stop("没找到这个任务的会话：用户可能还没点「发送」", 2)
            raise Stop(f"已发送，但第 {round_no} 轮还没有结果。先核对实际改动，不要重派", 3)
        time.sleep(min(POLL_SECONDS, max(0, deadline - time.time())))


def main(argv):
    if argv[:1] == ["cast"]:
        return cast(argv[1:])
    if argv[:2] == ["wb", "setup"]:
        return wb_setup(argv[2:])
    if argv[:2] == ["wb", "send"]:
        return wb_send(argv[2:])
    if argv[:2] == ["wb", "wait"]:
        return wb_wait(argv[2:])
    raise Stop(__doc__.strip())


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except Stop as stop:
        print(stop, file=sys.stderr)
        sys.exit(stop.code)
