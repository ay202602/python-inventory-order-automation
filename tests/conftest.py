# テスト共通の設定。リポジトリ直下の .env（Git管理外）があれば環境変数として読み込む。
# 各テストファイルより先に読み込まれるため、TEST_DATABASE_URL を import 時に参照できる。

from pathlib import Path

from dotenv import load_dotenv

# .env が無くてもエラーにならない。シェルで設定済みの環境変数は上書きしない
load_dotenv(Path(__file__).parent.parent / ".env")
