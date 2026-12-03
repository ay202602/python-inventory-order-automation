import os
import uuid
from collections.abc import Generator
from pathlib import Path

import psycopg
import pytest

import config
from db import stock_queries

# 実DBを使うテスト用の接続文字列（公開デモDBとは別のDBを指定すること。例: Neonのテスト用ブランチ）。
# 未設定のときは実DBを使うテストをskipする。テストDBには schema.sql を適用済みである前提。
TEST_DATABASE_URL = os.environ.get("TEST_DATABASE_URL")

requires_test_db = pytest.mark.skipif(
    not TEST_DATABASE_URL, reason="TEST_DATABASE_URL が未設定のため実DBテストをskip"
)


def test_reset_demo_data_converts_oserror_to_runtime_error(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
):
    """seed.sql が読めないとき、OSError ではなく RuntimeError になることを確認する。"""
    # 存在しないファイルを指すよう差し替える（読み込みが FileNotFoundError＝OSError になる）
    monkeypatch.setattr(stock_queries, "SEED_SQL_PATH", tmp_path / "missing.sql")

    with pytest.raises(RuntimeError, match="読み込めませんでした"):
        stock_queries.reset_demo_data()


@pytest.fixture
def item_id(monkeypatch: pytest.MonkeyPatch) -> Generator[int, None, None]:
    """テスト用DBに仕入先と備品を1件ずつ作り、備品IDを返す。終了時に作ったデータだけ削除する。

    履歴は0件（現在庫0）で始まる。名前は毎回ユニークにして、既存データやテスト同士と衝突させない。
    """
    assert TEST_DATABASE_URL is not None  # requires_test_db で未設定ならskip済み（型チェック用）

    url = TEST_DATABASE_URL

    # insert_movement / fetch_current_stock が、テスト用DBに接続するようにする
    monkeypatch.setattr(config, "get_database_url", lambda: url)

    suffix = uuid.uuid4().hex

    with psycopg.connect(url) as conn:
        supplier_id = conn.execute(
            "INSERT INTO suppliers (name) VALUES (%s) RETURNING id", (f"test-supplier-{suffix}",)
        ).fetchone()

        assert supplier_id is not None

        created_item_id = conn.execute(
            "INSERT INTO items (name, supplier_id, reorder_point, order_unit)"
            " VALUES (%s, %s, 1, 1) RETURNING id",
            (f"test-item-{suffix}", supplier_id[0]),
        ).fetchone()

        assert created_item_id is not None

    yield created_item_id[0]

    # 子 → 親の順に、このテストで作った行だけ削除する
    with psycopg.connect(url) as conn:
        conn.execute("DELETE FROM stock_movements WHERE item_id = %s", (created_item_id[0],))
        conn.execute("DELETE FROM items WHERE id = %s", (created_item_id[0],))
        conn.execute("DELETE FROM suppliers WHERE id = %s", (supplier_id[0],))


def _current_stock(item_id: int) -> int:
    """指定した備品の現在庫を返す。"""
    rows = stock_queries.fetch_current_stock()
    return next(row["current_stock"] for row in rows if row["item_id"] == item_id)


@requires_test_db
def test_insert_movement_accepts_inbound(item_id: int):
    """入庫は登録でき、現在庫が増えることを確認する。"""

    # 登録できたこと
    assert stock_queries.insert_movement(item_id=item_id, quantity=5) is True

    # 現在庫が5になること
    assert _current_stock(item_id) == 5


@requires_test_db
def test_insert_movement_accepts_outbound_within_stock(item_id: int):
    """現在庫の範囲内の出庫は登録でき、現在庫が減ることを確認する。"""
    stock_queries.insert_movement(item_id=item_id, quantity=5)

    # 登録できたこと
    assert stock_queries.insert_movement(item_id=item_id, quantity=-3) is True

    # 現在庫が5 - 3 = 2になること
    assert _current_stock(item_id) == 2


@requires_test_db
def test_insert_movement_accepts_outbound_of_exact_stock(item_id: int):
    """現在庫ちょうどの出庫（境界）は登録でき、現在庫が0になることを確認する。"""
    stock_queries.insert_movement(item_id=item_id, quantity=5)

    # 登録できたこと
    assert stock_queries.insert_movement(item_id=item_id, quantity=-5) is True

    # 現在庫が0になること
    assert _current_stock(item_id) == 0


@requires_test_db
def test_insert_movement_rejects_outbound_over_stock(item_id: int):
    """現在庫を超える出庫は登録されず、現在庫が変わらないことを確認する。"""
    stock_queries.insert_movement(item_id=item_id, quantity=5)

    # 登録されなかったこと
    assert stock_queries.insert_movement(item_id=item_id, quantity=-6) is False

    # 現在庫が5のままであること
    assert _current_stock(item_id) == 5


@requires_test_db
def test_insert_movement_rejects_outbound_when_no_stock(item_id: int):
    """履歴がない（現在庫0の）備品への出庫は登録されないことを確認する。"""
    # 登録されなかったこと
    assert stock_queries.insert_movement(item_id=item_id, quantity=-1) is False

    # 現在庫が0のままであること
    assert _current_stock(item_id) == 0
