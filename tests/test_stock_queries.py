from pathlib import Path

import pytest

from db import stock_queries


def test_reset_demo_data_converts_oserror_to_runtime_error(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
):
    """seed.sql が読めないとき、OSError ではなく RuntimeError になることを確認する。"""
    # 存在しないファイルを指すよう差し替える（読み込みが FileNotFoundError＝OSError になる）
    monkeypatch.setattr(stock_queries, "SEED_SQL_PATH", tmp_path / "missing.sql")

    with pytest.raises(RuntimeError, match="読み込めませんでした"):
        stock_queries.reset_demo_data()
