import streamlit as st

import config
from ui import movement_page, order_page, reset_panel, stock_page

config.setup_logging()

st.set_page_config(page_title="備品在庫・発注書自動作成", layout="wide")
st.title("備品在庫・発注書自動作成")

reset_panel.render()

# 画面を追加するときはここに st.Page を足す
pages = [
    st.Page(movement_page.render, title="入出庫登録", url_path="movement", default=True),
    st.Page(stock_page.render, title="在庫一覧・不足一覧", url_path="stock"),
    st.Page(order_page.render, title="発注書出力", url_path="order"),
]
# position="top" で上部タブ風に表示（st.tabs と違い、開いている画面のコードだけが実行される）
st.navigation(pages, position="top").run()
