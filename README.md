# python-inventory-order-automation
**公開アプリ**：[操作はこちらから](https://python-inventory-order-automation-henkm4nnzkewandgkqnvmb.streamlit.app/)

> **初回アクセス時の注意**
> 
> 12時間アクセスがないと、**アプリはスリープします**（Streamlit Community Cloud の仕様）。
> 次の画面が表示されたら、ボタンを押すと起動します（しばらく待つ場合があります）。
>
> *This app has gone to sleep due to inactivity. Would you like to wake it back up?*
> 
> **Yes, get this app back up!** ← ここをクリック（青いボタン）
>
> 出典: [Streamlit Docs – Manage your app（App hibernation）](https://docs.streamlit.io/deploy/streamlit-community-cloud/manage-your-app)

## 概要
- オフィス備品の在庫を管理し、発注点を下回った品目を一覧化するStreamlitアプリです。
- 在庫の確認漏れや手作業での在庫管理を行っている状況下で、在庫管理業務を効率化する目的で開発しました。
- 最終的には、不足品目の発注書をExcelで自動作成します（発注書出力は開発中）。
- データはPostgreSQL（Neon）に保存します。

## 機能
- **入出庫登録** ：備品ごとに入庫・出庫を登録（現在庫を超える出庫は登録前にエラー）
- **在庫一覧・不足一覧** ：全備品の現在庫と、発注点以下の備品・不足数を表示
- **デモデータの初期化**：サイドバーのボタンで初期状態に戻す（公開アプリは誰でも書き込めるため）
- **発注書出力（開発中）**：発注先ごとにExcelを作成してダウンロード

## 出力例
*（全機能実装後にスクリーンショットを追加）*

## 実行方法
Windows + PowerShell の例です。

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
```

1. [Neon](https://neon.tech/) でDBを作り、接続文字列を用意する
2. `.streamlit/secrets.toml.example` を `.streamlit/secrets.toml` にコピーし、`url` を接続文字列に置き換える（コミットしない）
3. `db/sql/schema.sql` → `db/sql/seed.sql` の順にDBへ流す（スキーマ作成とデモデータ投入）
4. 起動とテスト

```powershell
streamlit run streamlit_app.py
pytest
```

公開先（Streamlit Community Cloud）では、Settings → Secrets に `secrets.toml` と同じ内容を設定します。

## 動作環境・使用技術
> バージョンは `requirements.txt` を参照

| 区分 | ライブラリ | バージョン | 用途 |
|---|---|---|---|
| 言語 | Python | 3.12.10 | アプリ開発 |
| Webアプリ開発 | Streamlit | 1.67.0 | 在庫管理画面の作成 |
| データ加工・整形 | pandas | 3.1.1 | DBの加工、streamlitへの画面表示 |
| DB連携 | psycopg 3 (binary) | 3.3.8 | PostgreSQLとPythonの連携 | 
| データ管理 | PostgreSQL（Neon）| 18 | 在庫データの管理、DBのデプロイ |
| Excel処理  | openpyxl | 3.1.5 | 発注書発行 |
| テスト | pytest | 9.2.0 | テストコード実装 |

## 設計意図
### 在庫は履歴のSUMで計算
- 現在庫は列に持たせず、`stock_movements` の入庫（＋）・出庫（−）を合計・集計して求めました。
- 在庫数と履歴が食い違う不整合が起きないようにしています。

### 画面とロジックの分離
- 依存は一方向: `ui/` は「表示・入力のみ」に、 `stock/`・`orders/` は「判断・計算」、`db/` は「SQL(DB)」に分けて責務を分散させました。
- 判定や発注数量の計算がStreamlitに依存しないため、単体テストしやすい構成にしました。

### SQLとPythonの役割分担
- SQLで集計できることはSQL、複雑な加工はpandas/Pythonで行う判断をしました。
- SQLは常にパラメータ化し、文字列連結しない設計にしました。

### 接続は処理ごとに開閉
- Neon無料枠は計算資源が停止するため、接続を保持（`st.cache_resource`）せず、処理のたびに開いて閉じるを徹底しました。

### デモデータのリセット
- リセット用SQLは `seed.sql` に一元化し、`TRUNCATE` + `INSERT` を1トランザクションで実行します。
- 途中で失敗してもロールバックされ、データが空にならない設計にしました。

### 作らない機能
> 小さく作り切ることを優先しました。
- 発注状態管理・発注残・一括取込・グラフ・複数発注先

## 既知の制限
- 発注書を出力しても、入荷（入庫）登録をするまでは不足一覧に残り続ける（発注状態・発注残は管理しない）。
- 公開アプリは誰でも書き込めるため、データはいつでも初期化される可能性がある。

## ディレクトリ構成
```
python-inventory-order-automation/
├── .streamlit/            # Streamlit設定（secrets.toml.example）
│   └── secrets.toml.example
├── db/                    # DB接続とSQL
│   ├── sql/               # スキーマ・デモデータ・確認用SQL
│   │   ├── check.sql
│   │   ├── schema.sql
│   │   └── seed.sql
│   ├── __init__.py
│   ├── connection.py
│   └── stock_queries.py
├── docs/                  # 設計・開発計画
│   └── plan.md
├── tests/                 # 単体テスト（pytest）
│   ├── test_seed.py
│   └── test_stock.py
├── ui/                    # 画面表示と入力のみ
│   ├── __init__.py
│   ├── movement_page.py
│   ├── reset_panel.py
│   └── stock_page.py
├── .gitignore
├── CLAUDE.md
├── README.md
├── config.py
├── requirements-dev.txt
├── requirements.txt
├── stock.py
└── streamlit_app.py
```
