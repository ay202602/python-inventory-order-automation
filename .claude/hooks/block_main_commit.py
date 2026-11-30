"""PreToolUse hook: main/master ブランチ上での `git commit` をブロックする。

stdin に Claude Code から JSON が渡される。exit 2 + stderr でブロックし、
メッセージが Claude にフィードバックされる。
"""

import json
import re
import subprocess
import sys

PROTECTED_BRANCHES = {"main", "master"}
# `git commit` / `git -C path commit` を検出（`git commit-tree` などは除外）
GIT_COMMIT_PATTERN = re.compile(r"\bgit\b(?:\s+-\S+(?:\s+\S+)?)*\s+commit(?!-)\b")


def current_branch(cwd: str | None) -> str:
    result = subprocess.run(
        ["git", "branch", "--show-current"],
        cwd=cwd,
        capture_output=True,
        text=True,
        check=False,
    )
    return result.stdout.strip()


def main() -> int:
    # Windows の既定(cp932)だと日本語が文字化けするため UTF-8 に固定する
    sys.stdin.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    sys.stderr.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    data = json.load(sys.stdin)
    command: str = data.get("tool_input", {}).get("command", "")
    if not GIT_COMMIT_PATTERN.search(command):
        return 0

    branch = current_branch(data.get("cwd"))
    if branch in PROTECTED_BRANCHES:
        print(
            f"'{branch}' ブランチには直接コミットできません。"
            "機能ごとのブランチ（例: feat/xxx）を作成してからコミットしてください。",
            file=sys.stderr,
        )
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
