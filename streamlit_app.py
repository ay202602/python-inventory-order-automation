import streamlit as st

from ui.stock_page import render as render_stock_page

st.set_page_config(page_title="備品在庫・発注書自動作成", layout="wide")
st.title("備品在庫・発注書自動作成")

# 画面を追加するときはここに st.Page を足す（①入出庫登録・③発注書出力は今後）
pages = [st.Page(render_stock_page, title="在庫一覧・不足一覧", url_path="stock", default=True)]
st.navigation(pages).run()
