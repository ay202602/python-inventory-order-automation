# 画面③: 発注書出力。表示と入力のみ。不足判定は stock、発注数量・Excel作成は orders、SQLは db に任せる。

import datetime
import logging
from typing import cast

import pandas as pd
import psycopg
import streamlit as st

import orders
import stock
from db import stock_queries

logger = logging.getLogger(__name__)

XLSX_MIME = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def _log_download_clicked(supplier_name: str) -> None:
    """ダウンロードボタンが押されたときだけ呼ばれる（クリック時、再実行より先に1回）。

    押下の記録であり、保存ダイアログのキャンセルや保存完了までは検知できない。
    """
    logger.info("発注書のダウンロードボタンが押されました: supplier=%s", supplier_name)


def _show_supplier(supplier_name: str, items: pd.DataFrame, order_date: datetime.date) -> None:
    """1社分の明細表とダウンロードボタンを表示する。明細が最大行数を超えたらエラー表示だけにする。"""
    st.subheader(supplier_name)

    selected = cast(pd.DataFrame, items[["item_name", "order_quantity"]])
    st.dataframe(
        data=selected.rename(columns={"item_name": "備品名", "order_quantity": "発注数量"}),
        hide_index=True,
        width="stretch",
    )

    try:
        workbook = orders.build_order_workbook(
            supplier_name=supplier_name, order_date=order_date, items=items
        )
    except ValueError as e:  # 明細が最大行数超過。他の発注先は出力できるよう呼び出し側は続行する
        logger.warning("発注書を作成できませんでした: supplier=%s reason=%s", supplier_name, e)
        st.error(str(e))
        return

    st.download_button(
        label=f"{supplier_name} の発注書をダウンロード",
        data=workbook,
        file_name=f"発注書_{supplier_name}_{order_date:%Y%m%d}.xlsx",
        mime=XLSX_MIME,
        key=f"download_{supplier_name}",
        on_click=_log_download_clicked,
        args=(supplier_name,),
    )


def render() -> None:
    """不足している備品を発注先ごとにまとめ、発注書Excelのダウンロードボタンを表示する。"""
    st.header("発注書出力")
    st.button("再読込")  # 押すとスクリプトが再実行され、最新のデータを取り直す

    try:
        stock_df = stock.to_stock_df(stock_queries.fetch_current_stock())
    except RuntimeError as e:  # 接続文字列の未設定（メッセージに秘密情報は含まない）
        logger.exception("在庫の取得に失敗しました（設定エラー）")
        st.error(str(e))
        st.stop()
    except psycopg.Error:
        logger.exception("在庫の取得に失敗しました（DBエラー）")
        st.error("DBに接続できませんでした。接続文字列とNeonの状態を確認してください。")
        st.stop()

    order_df = orders.add_order_quantity(stock.extract_shortage(stock_df))
    items_by_supplier = orders.split_by_supplier(order_df)

    if not items_by_supplier:
        st.info("発注が必要な備品はありません。")
        return

    today = datetime.date.today()

    for supplier_name, items in items_by_supplier.items():
        _show_supplier(supplier_name=supplier_name, items=items, order_date=today)
