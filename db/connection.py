# DB接続。接続は使い回さず、呼び出し側が処理ごとに `with` で開閉する。
# DB層のエラーログはここ（log_db_errors / get_connection）に集約し、UI側ではログしない。

import logging
from collections.abc import Generator
from contextlib import contextmanager

import psycopg

import config

logger = logging.getLogger(__name__)

# Neon の無料枠は停止状態からの起動に時間がかかるため余裕を持たせる
CONNECT_TIMEOUT_SEC = 10

# 画面にそのまま表示する。接続文字列（パスワード）を含めないよう固定文言にする
CONNECTION_ERROR_MESSAGE = (
    "DBに接続できませんでした。Neonが起動中の可能性があります。"
    "しばらくしてから再読み込みしてください。"
)


def _connect(url: str) -> psycopg.Connection:
    return psycopg.connect(url, connect_timeout=CONNECT_TIMEOUT_SEC)


def get_connection() -> psycopg.Connection:
    """新しい接続を返す。`with get_connection() as conn:` で使うこと。

    接続失敗（OperationalError）は短くリトライし、それでも失敗したら RuntimeError にする
    （UIは RuntimeError のメッセージをそのまま表示する）。
    接続文字列の未設定は RuntimeError（config 由来）のままログして再送出する。
    """
    try:
        url = config.get_database_url()
    except RuntimeError:
        logger.exception("DB接続文字列の取得に失敗しました（設定エラー）")
        raise

    # 1回目。Neonの起動待ちで失敗することがあるため、失敗したら1回だけリトライする
    try:
        return _connect(url)
    except psycopg.OperationalError:
        logger.warning("DB接続に失敗したため、リトライします")

    # 2回目（リトライ）。これも失敗したら利用者向けの RuntimeError にする
    try:
        return _connect(url)
    except psycopg.OperationalError as e:
        logger.exception("リトライ後もDB接続に失敗しました")
        raise RuntimeError(CONNECTION_ERROR_MESSAGE) from e


# 戻り値の型 Generator[None, None, None] は「値を返さず、yield を1回だけ行う関数」を表す
# （@contextmanager が要求する型。1つ目の None が yield で渡す値 = 何も渡さない、の意味）
@contextmanager
def log_db_errors(operation: str) -> Generator[None, None, None]:
    """ブロック内で psycopg.Error が起きたら、操作名つきでログして再送出する。"""
    try:
        # yield で with ブロックに制御を渡す。with の中身はこの位置で実行される。
        # ブロック内で例外が起きると、この yield の位置で例外が投げられて except に入る。
        # 正常に終われば except には入らず、そのまま関数が終わる。
        yield
    except psycopg.Error:
        logger.exception("%s に失敗しました", operation)
        raise  # ログしたあと例外をそのまま再送出する（握りつぶさず、UIの except に渡す）
