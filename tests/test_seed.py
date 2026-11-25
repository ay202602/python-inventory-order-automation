from db.stock_queries import SEED_SQL_PATH


def test_seed_sql_contains_truncate_statement():
    """seed.sql がアプリで使う3テーブルすべてを TRUNCATE していることを確認する。"""
    sql = SEED_SQL_PATH.read_text(encoding="utf-8")

    assert "TRUNCATE TABLE stock_movements, items, suppliers" in sql


def test_seed_sql_has_no_drop_or_percent():
    """seed.sql に DROP 文も '%' も含まれていないことを確認する。"""
    sql = SEED_SQL_PATH.read_text(encoding="utf-8").upper()

    # DROP文を含まないこと（デモ画面から実行してもテーブルが消えないようにするため）
    assert "DROP " not in sql

    # %を含まないこと（パラメータなしで複数文を1回で実行する前提が崩れないようにするため）
    assert "%" not in sql
