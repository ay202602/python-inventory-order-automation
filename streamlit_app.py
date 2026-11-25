import streamlit as st

from ui.movement_page import render as render_movement_page
from ui.reset_panel import render as render_reset_panel
from ui.stock_page import render as render_stock_page

st.set_page_config(page_title="備品在庫・発注書自動作成", layout="wide")
st.title("備品在庫・発注書自動作成")

render_reset_panel()

# 画面を追加するときはここに st.Page を足す（③発注書出力は今後）
pages = [
    st.Page(render_movement_page, title="入出庫登録", url_path="movement", default=True),
    st.Page(render_stock_page, title="在庫一覧・不足一覧", url_path="stock"),
]
# position="top" で上部タブ風に表示（st.tabs と違い、開いている画面のコードだけが実行される）
st.navigation(pages, position="top").run()
