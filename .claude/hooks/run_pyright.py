"""PostToolUse hook: 編集した .py ファイルに pyright(standard) を実行する。

型エラーがあれば exit 2 + stderr で Claude にフィードバックする。
pyright が未導入・タイムアウトの場合は警告のみで通す（exit 0）。
"""

import json
import subprocess
import sys
from pathlib import Path

TIMEOUT_SEC = 60


def main() -> int:
    # Windows の既定(cp932)だと日本語が文字化けするため UTF-8 に固定する
    sys.stdin.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    sys.stderr.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    data = json.load(sys.stdin)
    file_path: str = data.get("tool_input", {}).get("file_path", "")
    path = Path(file_path)
    if path.suffix != ".py" or ".venv" in path.parts:
        return 0

    try:
        result = subprocess.run(
            [sys.executable, "-m", "pyright", str(path)],
            cwd=data.get("cwd"),
            capture_output=True,
            encoding="utf-8",
            errors="replace",
            timeout=TIMEOUT_SEC,
            check=False,
        )
    except subprocess.TimeoutExpired:
        print(f"pyright が {TIMEOUT_SEC} 秒でタイムアウトしました（スキップ）", file=sys.stderr)
        return 0

    if "No module named pyright" in result.stderr:
        print("pyright が未インストールです（スキップ）", file=sys.stderr)
        return 0

    if result.returncode != 0:
        print(result.stdout or result.stderr, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
