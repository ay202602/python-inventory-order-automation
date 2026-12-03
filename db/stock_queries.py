import logging
from pathlib import Path
from typing import Any

from psycopg.rows import dict_row

from db import connection

logger = logging.getLogger(__name__)

# 在庫に関するSQL。現在庫は列に持たず stock_movements の SUM で計算する。
# 履歴が0件の備品も在庫0で出すため LEFT JOIN + COALESCE を使う
# current_stock はPythonのintとして扱いやすくするためint型に変換
CURRENT_STOCK_SQL = """
SELECT
    i.id                              AS item_id,
    i.name                            AS item_name,
    s.name                            AS supplier_name,
    i.reorder_point                   AS reorder_point,
    i.order_unit                      AS order_unit,
    COALESCE(SUM(m.quantity), 0)::int AS current_stock
FROM items AS i
INNER JOIN suppliers AS s ON s.id = i.supplier_id
LEFT JOIN stock_movements AS m ON m.item_id = i.id
GROUP BY i.id, i.name, s.name, i.reorder_point, i.order_unit
ORDER BY i.id ASC
"""


# 出入庫を1件登録する。日付は列のDEFAULT（日本時間の今日）に任せるため指定しない
# 現在庫は SUM で計算するため CHECK 制約では在庫マイナスを防げない。
# そこで「入庫（＋）または登録後の在庫が0以上」のときだけ挿入する（条件を満たさなければ0行）。
# SELECT 句のプレースホルダは型が決まらずエラーになるため ::int でキャストしている
INSERT_MOVEMENT_SQL = """
INSERT INTO stock_movements (item_id, quantity)
SELECT %(item_id)s::int, %(quantity)s::int
WHERE %(quantity)s::int > 0
    OR (
        SELECT COALESCE(SUM(quantity), 0)
        FROM stock_movements
        WHERE item_id = %(item_id)s::int
    ) + %(quantity)s::int >= 0
"""


def insert_movement(item_id: int, quantity: int) -> bool:
    """出入庫を1件登録する。quantity は入庫が＋、出庫が−（符号付き）。

    登録後の在庫がマイナスになる出庫は登録せず False を返す（登録できたら True）。
    画面の現在庫が古い場合でも在庫がマイナスにならないようにする最後の砦。
    """
    # with conn: はブロックを正常終了するとコミット、例外ならロールバックする
    with connection.log_db_errors("入出庫の登録"), connection.get_connection() as conn:
        cur = conn.execute(INSERT_MOVEMENT_SQL, {"item_id": item_id, "quantity": quantity})
        inserted = cur.rowcount == 1

    if not inserted:
        logger.warning("在庫不足のため入出庫を登録しませんでした: item_id=%s quantity=%s", item_id, quantity)
        return False

    logger.info("入出庫を登録しました: item_id=%s quantity=%s", item_id, quantity)
    return True


# 型ヒント： dict[DB列名, なんでも入る型（上記のクエリはintとstrが混在しているため）
def fetch_current_stock() -> list[dict[str, Any]]:
    """全備品の現在庫を1備品1行で返す（キーは SQL の別名と同じ）。"""
    with connection.log_db_errors("在庫の取得"), connection.get_connection() as conn:
        # pandasに渡しやすくするため取り出した1行をdictとして変換
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute(CURRENT_STOCK_SQL)
            return cur.fetchall()


# デモデータのリセット用SQL。seed.sql は TRUNCATE + INSERT のみ（DROPを含む schema.sql は使わない）
SEED_SQL_PATH = Path(__file__).parent / "sql" / "seed.sql"


def reset_demo_data() -> None:
    """全データを消して seed.sql のデモデータに戻す。"""
    # str だと Pylance の型エラーになる（psycopg は LiteralString/bytes のみ許可）ため bytes で読む
    try:
        sql = SEED_SQL_PATH.read_bytes()
    except OSError as e:  # ファイル欠落・権限・パス違いなど。UIが扱える RuntimeError に変換する
        logger.exception("seed.sql を読み込めませんでした: %s", SEED_SQL_PATH)
        raise RuntimeError("初期化用のSQLファイルを読み込めませんでした。") from e

    logger.info("デモデータの初期化を開始します")

    # パラメータ無しなら複数文を1回で実行できる。with により1トランザクション
    # 途中で失敗すれば全てロールバックされ、データが空になることはない
    with connection.log_db_errors("デモデータの初期化"), connection.get_connection() as conn:
        conn.execute(sql)
    logger.info("デモデータの初期化が完了しました")
