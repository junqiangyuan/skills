"""在隔离用户插件和 hook 的评测中，向 Claude CLI 传递模型和网关配置。"""
import json
import os
import sys
from pathlib import Path


# 地址、认证和自定义请求头必须来自同一处。即使显式置空也不从另一处补值。
GATEWAY = {
    "ANTHROPIC_BASE_URL", "ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN",
    "ANTHROPIC_CUSTOM_HEADERS", "CLAUDE_CODE_OAUTH_TOKEN",
    "CLAUDE_CODE_USE_BEDROCK", "CLAUDE_CODE_USE_VERTEX", "CLAUDE_CODE_USE_FOUNDRY",
}


def main():
    env = os.environ.copy()
    path = Path(env.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude") / "settings.json"
    try:
        settings = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
    except (OSError, ValueError) as error:
        sys.exit(f"无法读取 {path}：{error}")
    if not isinstance(settings, dict) or not isinstance(settings.get("env", {}), dict):
        sys.exit(f"{path} 的顶层和 env 必须是 JSON 对象")

    use_gateway = GATEWAY.isdisjoint(env)
    for key, value in settings.get("env", {}).items():
        if key in GATEWAY:
            if not use_gateway:
                continue
        elif not (key.startswith(("ANTHROPIC_MODEL", "ANTHROPIC_DEFAULT_", "CLAUDE_CODE_MODEL_"))
                  or key in {"ANTHROPIC_SMALL_FAST_MODEL", "ENABLE_TOOL_SEARCH"}):
            continue
        if not isinstance(value, str):
            sys.exit(f"{path} 的 env.{key} 必须是字符串")
        env.setdefault(key, value)

    model = os.environ.get("ANTHROPIC_MODEL") or settings.get("model")
    if model is not None and not isinstance(model, str):
        sys.exit(f"{path} 的 model 必须是字符串")
    args = ["--model", model] if model else []
    os.execvpe("claude", ["claude", *args, *sys.argv[1:]], env)


if __name__ == "__main__":
    main()
