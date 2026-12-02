# デモデータ初期化。公開アプリは誰でも書き込めるため、全画面共通でサイドバーに置く。

import logging

import psycopg
import streamlit as st

from db import stock_queries

logger = logging.getLogger(__name__)


@st.dialog("デモデータの初期化")
def _confirm_dialog() -> None:
    """確認ダイアログ。実行ボタンが押されたときだけリセットする。"""
    st.write("入出庫の履歴を含む全データが、初期のデモデータに戻ります。")

    confirmed = st.button("初期化する", type="primary")

    if not confirmed:
        return

    try:
        stock_queries.reset_demo_data()
    except RuntimeError as e:  # 接続文字列の未設定（メッセージに秘密情報は含まない）
        logger.exception("デモデータの初期化に失敗しました（設定エラー）")
        st.error(str(e))
        return
    except psycopg.Error:
        logger.exception("デモデータの初期化に失敗しました（DBエラー）")
        # 詳細は接続文字列を含み得るため画面には表示しない
        st.error("初期化に失敗しました。時間をおいて再度お試しください。")
        return

    # ダイアログを閉じて再描画しても出せるよう session_state に退避
    st.session_state["reset_success"] = "デモデータを初期化しました。"
    st.rerun()


def render() -> None:
    """サイドバーに初期化ボタンを表示する。"""
    if message := st.session_state.pop("reset_success", None):
        st.sidebar.success(message)

    if st.sidebar.button("デモデータを初期化"):
        _confirm_dialog()
