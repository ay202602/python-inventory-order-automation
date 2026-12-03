# 画面②: 在庫一覧＋不足一覧。表示と入力のみ。判定・整形は stock、SQLは db に任せる。

from typing import cast

import pandas as pd
import psycopg
import streamlit as st

import stock
from db import stock_queries

# 表示用の日本語列名（表示の都合なので stock ではなく ui に置く）
COLUMN_LABELS = {
    "item_id": "ID",
    "item_name": "備品名",
    "supplier_name": "発注先",
    "reorder_point": "発注点",
    "current_stock": "現在庫",
    "shortage": "不足数",
    "order_unit": "発注単位",
}


def _show(df: pd.DataFrame) -> None:
    """COLUMN_LABELS の並び順で列を並べ、日本語列名に変えて、行番号なしで表示する。"""
    # df にある列だけ選ぶ（在庫一覧には shortage 列がないため）
    columns = [c for c in COLUMN_LABELS if c in df.columns]
    selected = cast(pd.DataFrame, df[columns])
    st.dataframe(data=selected.rename(columns=COLUMN_LABELS), hide_index=True, width="stretch")


def render() -> None:
    """在庫一覧と不足一覧を表示する。データは表示のたびにDBから取得する（最新を見せるためキャッシュしない）。"""
    st.header("在庫一覧・不足一覧")
    st.button("再読込")  # 押すとスクリプトが再実行され、最新のデータを取り直す

    try:
        stock_df = stock.to_stock_df(stock_queries.fetch_current_stock())
    except RuntimeError as e:  # 接続文字列の未設定・DB接続失敗（メッセージに秘密情報は含まない。ログはdb層）
        st.error(str(e))
        st.stop()
    except psycopg.Error:
        # 接続文字列を含み得るため、例外の詳細は表示しない
        st.error("在庫の取得に失敗しました。時間をおいて再度お試しください。")
        st.stop()

    st.subheader("在庫一覧")
    _show(stock_df)

    st.subheader("不足一覧（現在庫 ≦ 発注点）")
    shortage_df = stock.extract_shortage(stock_df)
    if shortage_df.empty:
        st.success("発注が必要な備品はありません。")
    else:
        st.warning(f"{len(shortage_df)} 件の備品が発注点以下です。")
        _show(shortage_df)
