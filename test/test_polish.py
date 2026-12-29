"""用临时 HOME 和模拟 Claude CLI 离线验证 polish 评测。"""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


RUN = Path(__file__).resolve().parents[1] / "skills/polish/evals/run.sh"
CASE = "already-good-draft"
OTHER = "code-hidden-bugs"
FAKE = r'''
import json, os, sys
from pathlib import Path

case = Path.cwd().parent.name
turn = 2 if "--resume" in sys.argv else 1
keys = ["ANTHROPIC_API_KEY", "ANTHROPIC_BASE_URL", "ANTHROPIC_AUTH_TOKEN",
        "ANTHROPIC_CUSTOM_HEADERS", "ANTHROPIC_DEFAULT_SONNET_MODEL", "UNRELATED"]
record = {"args": sys.argv[1:], "env": {k: os.environ[k] for k in keys if k in os.environ}}
Path(f"../call{turn}.json").write_text(json.dumps(record))
mode = os.getenv("MODE") if case == "already-good-draft" else None
if mode == "fail1" and turn == 1:
    sys.exit(7)
if mode == "empty" and turn == 2:
    sys.exit(0)
print(json.dumps({"type": "result", "is_error": mode == "error", "result": case + " 完成"}))
if mode == "fail2" and turn == 2:
    sys.exit(8)
'''


class PolishEvalTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.settings = self.home / ".claude/settings.json"
        self.settings.parent.mkdir()
        cli = self.home / "claude"
        cli.write_text(f"#!{sys.executable}\n" + FAKE)
        cli.chmod(0o755)

    def evaluate(self, *cases, **env):
        # PATH 里只允许临时目录提供 claude，避免误用开发机的真实账号。
        path = f"{self.home}:/usr/bin:/bin"
        if not Path("/usr/bin/uuidgen").exists():
            uuid = self.home / "uuidgen"
            uuid.write_text(f"#!{sys.executable}\nimport uuid\nprint(uuid.uuid4())\n")
            uuid.chmod(0o755)
        return subprocess.run(["bash", RUN, "results", *(cases or [CASE])], cwd=self.home,
                              env={"HOME": str(self.home), "PATH": path, **env},
                              text=True, capture_output=True, timeout=30)

    def call(self, turn):
        return json.loads((self.home / f"results/{CASE}/call{turn}.json").read_text())

    def test_selected_profile_applies_to_both_turns(self):
        self.settings.write_text("invalid")
        profile = self.home / "active profile"
        profile.mkdir()
        gateway = {"ANTHROPIC_BASE_URL": "https://profile.invalid", "ANTHROPIC_AUTH_TOKEN": "test"}
        (profile / "settings.json").write_text(json.dumps({
            "model": "profile-model", "env": {**gateway, "UNRELATED": "ignored"}}))
        proc = self.evaluate(CLAUDE_CONFIG_DIR=profile.name)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        first, second = self.call(1), self.call(2)
        for record in [first, second]:
            self.assertEqual(record["env"], gateway)
            self.assertEqual(record["args"][:2], ["--model", "profile-model"])
            self.assertEqual(record["args"][record["args"].index("--setting-sources") + 1], "project")
        self.assertEqual(first["args"][first["args"].index("--session-id") + 1],
                         second["args"][second["args"].index("--resume") + 1])

    def test_shell_gateway_never_combines_with_file_credentials_or_address(self):
        self.settings.write_text(json.dumps({"model": "file", "env": {
            "ANTHROPIC_BASE_URL": "https://file.invalid", "ANTHROPIC_AUTH_TOKEN": "file",
            "ANTHROPIC_CUSTOM_HEADERS": "X-Test: file", "ANTHROPIC_DEFAULT_SONNET_MODEL": "alias"}}))
        for shell in [{"ANTHROPIC_API_KEY": "shell"}, {"ANTHROPIC_BASE_URL": "https://shell.invalid"}]:
            with self.subTest(shell=shell):
                self.assertEqual(self.evaluate(ANTHROPIC_MODEL="shell", **shell).returncode, 0)
                self.assertEqual(self.call(1)["env"], {**shell, "ANTHROPIC_DEFAULT_SONNET_MODEL": "alias"})
                self.assertEqual(self.call(1)["args"][:2], ["--model", "shell"])

    def test_missing_settings_uses_cli_default(self):
        self.assertEqual(self.evaluate().returncode, 0)
        self.assertNotIn("--model", self.call(1)["args"])
        self.settings.write_text("{")
        failed = self.evaluate()
        self.assertNotEqual(failed.returncode, 0)
        self.assertNotIn(CASE + " 完成", failed.stdout)
        self.assertIn("settings.json", (self.home / f"results/{CASE}/turn1.err").read_text())

    def test_parallel_failure_still_summarizes_other_case(self):
        for mode in ["fail1", "fail2", "empty", "error"]:
            with self.subTest(mode=mode):
                proc = self.evaluate(CASE, OTHER, MODE=mode)
                self.assertNotEqual(proc.returncode, 0)
                self.assertIn(OTHER + " 完成", proc.stdout)
                if mode == "fail1":
                    self.assertFalse((self.home / f"results/{CASE}/call2.json").exists())


if __name__ == "__main__":
    unittest.main()
