# 画面①: 入出庫登録。表示と入力のみ。符号変換・検証は stock、SQLは db に任せる。

import psycopg
import streamlit as st

import stock
from db import stock_queries


def render() -> None:
    """入出庫登録フォームを表示し、送信されたらDBに1件登録する。
    ---全体の流れ---
    1. 表示：st.header ~ st.successまで。タイトルと成功メッセージを表示
    2. 取得：stock_dfの取得、備品0件で早期終了、表示用データの準備
    3. 入力：入力フォーム(st.form)
    4. 検証：備品未選択、現在庫を超える出庫へのエラー対策
    5. 登録：DBへの登録
    6. 再描画と成功表示：st.session_stateにて成功表示を保存
    """

    # 1. 表示
    st.header("入出庫登録")

    # 登録後の再実行を跨いで成功メッセージを出すため session_state に退避している
    if message := st.session_state.pop("movement_success", None):
        st.success(message)

    # 2. df取得
    try:
        stock_df = stock.to_stock_df(stock_queries.fetch_current_stock())
    except RuntimeError as e:  # 接続文字列の未設定・DB接続失敗（メッセージに秘密情報は含まない。ログはdb層）
        st.error(str(e))
        st.stop()
    except psycopg.Error:
        st.error("在庫の取得に失敗しました。時間をおいて再度お試しください。")
        st.stop()

    if stock_df.empty:
        st.info("備品が登録されていません。")
        st.stop()

    # 3. 入力
    # 列ごとに tolist() でPython標準型のリストにする（itertuples/.iloc だとPylanceがpandasのScalar型と見なし int() で型エラーになる）
    item_ids: list[int] = stock_df["item_id"].tolist()
    item_names: list[str] = stock_df["item_name"].tolist()
    stocks: list[int] = stock_df["current_stock"].tolist()

    # 備品ID → 備品名 / 現在庫 の対応。ラベルは選択肢の表示用（値は備品ID）
    name_by_id = dict(zip(item_ids, item_names))  # 備品ID: 備品名
    stock_by_id = dict(zip(item_ids, stocks))  # 備品ID: 現在庫
    labels = {i: f"{name_by_id[i]}（現在庫: {stock_by_id[i]}）" for i in item_ids}

    with st.form("movement_form", clear_on_submit=True):
        # 表示上は labels の値（備品名と現在庫）、戻り値は備品ID
        item_id = st.selectbox("備品", options=list(labels), format_func=lambda i: labels[i])

        kind = st.radio("区分", options=[stock.KIND_IN, stock.KIND_OUT], horizontal=True)

        quantity = st.number_input("数量", min_value=1, step=1, value=1)
        submitted = st.form_submit_button("登録")

    if not submitted:
        return

    # 4. 検証（バリデーション）
    # selectbox の戻り値は int | None。未選択（None）を除いて以降 int として扱えるようにする
    if item_id is None:
        st.error("備品を選択してください。")
        return

    # 検証用の現在庫は、このスクリプト実行の冒頭で取得済みの値を使う
    error = stock.validate_movement(
        kind=kind, quantity=int(quantity), current_stock=stock_by_id[item_id]
    )

    if error:
        st.error(error)
        return

    # 5. DB入力
    try:
        registered = stock_queries.insert_movement(
            item_id=item_id,
            quantity=stock.to_signed_quantity(kind=kind, quantity=int(quantity)),
        )
    except RuntimeError as e:  # 接続文字列の未設定・DB接続失敗（ログはdb層）
        st.error(str(e))
        return
    except psycopg.Error:
        st.error("登録に失敗しました。時間をおいて再度お試しください。")
        return

    # 画面の現在庫が古く、登録時点では在庫が足りなかった場合（DB側で拒否された）
    if not registered:
        st.error("在庫が不足しているため登録できませんでした。画面を更新して現在庫を確認してください。")
        return

    # 再描写と成功表示
    st.session_state["movement_success"] = (
        f"{name_by_id[item_id]} を{kind} {int(quantity)} 登録しました。"
    )
    st.rerun()  # 最新の現在庫でフォームを描き直す
