# python-inventory-order-automation
**公開アプリ**：[操作はこちらから](https://python-inventory-order-automation-hpd3rlxspt4qnuy3ojbrkq.streamlit.app/)

> [!WARNING]
> **初回アクセス時の注意**
> 
> **12時間アクセスがないと、アプリはスリープします**（Streamlit Community Cloud の仕様）。
>
> ↓スリープ画面に表示されている以下の文言のボタンを押して下さい。（青いボタンです）
> 
> **[ Yes, get this app back up! ]** 
>
> 出典： [Streamlit Docs – Manage your app（App hibernation）](https://docs.streamlit.io/deploy/streamlit-community-cloud/manage-your-app)

## 概要
- オフィス備品の在庫を管理し、発注点を下回った品目を一覧化するStreamlitアプリです。
- 在庫の確認漏れや手作業での在庫管理を行っている状況下で、在庫管理業務を効率化する目的で開発しました。
- 不足品目の発注書を、発注先ごとにExcelで自動作成します。
- データはPostgreSQL（Neon）に保存します。

>[!NOTE]
>当アプリで使用しているデータは、すべて**ダミーデータ**であり実際の企業・団体・個人とは無関係です。

## 機能
- **入出庫登録** ：備品ごとに入庫・出庫を登録（現在庫を超える出庫は登録前にエラー）
- **在庫一覧・不足一覧** ：全備品の現在庫と、発注点以下の備品・不足数を表示
- **デモデータの初期化**：サイドバーのボタンで初期状態に戻す（公開アプリは誰でも書き込めるため）
- **発注書出力**：不足品目を発注先ごとにまとめ、発注単位で切り上げた数量の発注書Excel（雛形：`templates/order_template.xlsx`）をダウンロード

## 出力例
### 1. 入出庫登録画面
![入出庫登録](image/movement_page.png)

#### （操作完了時）
![登録完了](image/movement_success.png)

#### （エラー時）
![登録エラー](image/movement_error.png)

### 2. 在庫一覧・不足一覧画面
![在庫一覧・不足一覧画面1](image/stock_page1.png)
![在庫一覧・不足一覧画面2](image/stock_page2.png)

### 3. 発注書出力画面（一部抜粋）
![発注書出力](image/order_page.png)

### 4. デモデータリセット画面
![デモデータリセット](image/reset_panel.png)

#### デモデータリセット完了画面
![リセット完了](image/reset_success.png)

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

### 実DBテスト（任意）
在庫マイナス防止などDBの判定は、実DBに対するテストで検証しています。
1. `.env.example` を `.env` にコピーし、`TEST_DATABASE_URL` に**公開デモDBとは別のDB**（例：Neonのブランチ）の接続文字列を設定する（`.env` はコミットしない）
2. テスト用DBに `db/sql/schema.sql` を適用する
3. `pytest` を実行する

`TEST_DATABASE_URL` が未設定のときは、実DBテストだけ skip されます。

## 動作環境・使用技術
> バージョンは `requirements.txt` / `requirements-dev.txt` を参照

| 区分 | ライブラリ | バージョン | 用途 |
|---|---|---|---|
| 言語 | Python | 3.12.10 | アプリ開発 |
| Webアプリ開発 | Streamlit | 1.67.0 | 在庫管理画面の作成 |
| データ加工・整形 | pandas | 3.1.1 | DBの加工、streamlitへの画面表示 |
| DB連携 | psycopg 3 (binary) | 3.3.8 | PostgreSQLとPythonの連携 | 
| データ管理 | PostgreSQL（Neon）| 18 | 在庫データの管理、DBのデプロイ |
| Excel処理  | openpyxl | 3.1.5 | 発注書発行 |
| テスト（開発用） | pytest | 9.2.0 | テストコード実装 |
| DBテスト（開発用） | python-dotenv | 1.2.4 | `.env` から実DBテスト用の接続文字列を読み込む |

## 設計意図
### 在庫は履歴のSUMで計算
- 現在庫は列に持たせず、`stock_movements` の入庫（＋）・出庫（−）を合計・集計して求めました。
- 在庫数と履歴が食い違う不整合が起きないようにしています。

### 画面とロジックの分離
- 依存は一方向: `ui/` は「表示・入力のみ」に、 `stock/`・`orders/` は「判断・計算」、`db/` は「SQL(DB)」に分けて責務を分散させました。
- 判定や発注数量の計算（`orders.calc_order_quantity` など）がStreamlitに依存しないため、単体テストしやすい構成にしました。

### SQLとPythonの役割分担
- SQLで集計できることはSQL、複雑な加工はpandas/Pythonで行う判断をしました。
- SQLは常にパラメータ化し、文字列連結しない設計にしました。

### 接続は処理ごとに開閉
- Neon無料枠は計算資源が停止するため、接続を保持（`st.cache_resource`）せず、処理のたびに開いて閉じるを徹底しました。

### 在庫マイナス防止は2か所（目的が違うため重複ではない）
- `stock.validate_movement`（UI側の事前チェック）：入力時に「在庫が足りません」と分かりやすいメッセージを出します。
- `db/stock_queries.py` の `insert_movement`（DB側のINSERT条件）：画面の在庫が古いとき（別タブで更新済み、公開アプリで他の人が書き込んだ場合）でもマイナスにしない最後の砦として設定しました。
- どちらかを消した場合の影響：
  - UI側を消すと、分かりやすいメッセージを出せません。
  - DB側を消すと、画面の在庫が古いときにマイナスの出庫が登録されます。
- `db` は `stock` を呼べない（依存は `ui` → `stock`/`orders` → `db` の一方向）ため、DB側には自前の判定が必要です。

### CHECK制約を使わなかった理由
- 現在庫は列を持たず `stock_movements` のSUMで計算するため、行単位のCHECK制約では「在庫の合計がマイナスにならない」ことを表現できません。
- 代わりに、INSERTの条件を「入庫（`quantity > 0`）、または登録後の在庫が0以上」にしました。条件を満たさないと0行になり、`insert_movement` が `False` を返し、UIがエラーを表示します。

### トランザクション
- 接続は `with get_connection() as conn:` で開き、正常終了でコミット、例外でロールバックします（psycopg 3の動作）。
- デモデータのリセットは、リセット用SQLを `seed.sql` に一元化し、`TRUNCATE` + `INSERT` を1回の `execute` で1トランザクションとして実行します。途中で失敗しても全てロールバックされ、データが空にならない設計にしました。
- `insert_movement` はINSERT1文で原子的なため、追加の処理は不要と判断しました。

### Excel発注書は雛形方式
- 雛形Excelを `load_workbook` で読み込み、セルに値を書き込みます。体裁は雛形側で調整でき、コードは値を書くだけで済みます。
- コードが参照するセル位置（宛名・発注日・明細開始行・最大行数）は `OrderSheetLayout` に集約し、雛形を変えたときの修正箇所を1か所にしました。
- クラウド上ではファイル保存してもユーザーに届かないため、`BytesIO` でメモリ上に作成し `st.download_button` で渡します。

### エラー処理とログ
- DB層のエラーログは `log_db_errors` に集約し、UI側では `RuntimeError` のメッセージを表示するだけにしました。
- DB接続失敗は1回だけリトライします（Neon無料枠の起動待ちを想定）。画面には接続文字列（パスワード）を含まない固定文言を表示します。

### テスト方針
- `MagicMock` はSQLのWHERE条件を実行しないため、在庫判定を検証できません（WHERE条件を外してもテストが通ってしまう）。
- そこで、公開デモDBとは別のテスト用DBに対する実DBテストにしました。WHERE条件を外すと「超過出庫」「在庫0で出庫」の2件が失敗することを確認済みで、テストが在庫チェックを守っています。

### 作らない機能
> 小さく作り切ることを優先しました。
- 発注状態管理・発注残・一括取込・グラフ・複数発注先

## 既知の制限
- 発注書を出力しても、入荷（入庫）登録をするまでは不足一覧に残り続ける（発注状態・発注残は管理しない）。
- 発注書の明細は1枚（最大20行）まで。超えるとエラーになり、複数ページには対応しない。
- 同時に出庫が来た場合の排他制御（行ロック・SERIALIZABLE）はしていない（利用者は総務担当1人の想定）。
- 新規の備品を追加できない（DBにて用意している備品のみ入出庫できる）

## ディレクトリ構成
```
python-inventory-order-automation
├── .claude/               # Claude Code設定・フック
│   ├── hooks/
│   │   ├── block_main_commit.py
│   │   └── run_pyright.py
│   │
│   └── settings.json
│
├── .devcontainer/
│   └── devcontainer.json
│
├── .streamlit/            # Streamlit設定（secrets.toml.example）
│   └── secrets.toml.example
│
├── db/                    # DB接続とSQL
│   ├── sql/               # スキーマ・デモデータ・確認用SQL
│   │   ├── check.sql
│   │   ├── schema.sql
│   │   └── seed.sql
│   │
│   ├── __init__.py
│   ├── connection.py
│   └── stock_queries.py
│
├── docs/                  # 設計・開発計画
│   └── plan.md
│
├── image/                 # README用の画像
├── templates/             # 発注書の雛形Excel
│   └── order_template.xlsx
│
├── tests/                 # 単体テスト（pytest）
│   ├── conftest.py
│   ├── test_connection.py
│   ├── test_orders.py
│   ├── test_seed.py
│   ├── test_stock.py
│   └── test_stock_queries.py
│
├── ui/                    # 画面表示と入力のみ
│   ├── __init__.py
│   ├── movement_page.py
│   ├── order_page.py
│   ├── reset_panel.py
│   └── stock_page.py
│
├── .env.example           # 実DBテスト用の設定例
├── .gitignore
├── CLAUDE.md
├── README.md
├── config.py
├── orders.py              # 発注数量計算・Excel作成
├── pyproject.toml
├── requirements-dev.txt
├── requirements.txt
├── stock.py               # 不足判定・pandas整形
└── streamlit_app.py
```
