from unittest.mock import Mock

import psycopg
import pytest

import config
from db import connection

SECRET_URL = "postgresql://user:secret-password@example.invalid/db"


@pytest.fixture(autouse=True)
def _fake_database_url(monkeypatch: pytest.MonkeyPatch) -> None:
    """st.secrets を使わず、ダミーの接続文字列を返すようにする。"""
    monkeypatch.setattr(config, "get_database_url", lambda: SECRET_URL)


def test_get_connection_retries_once_and_succeeds(monkeypatch: pytest.MonkeyPatch):
    """1回目が OperationalError でも、2回目で成功すれば接続を返すことを確認する。"""
    # 本物の接続の代わりのダミー。「同じものが返ってきたか」を見るだけなので中身は何でもよい
    fake_conn = object()

    # 1回目は例外、2回目は fake_conn を返す
    mock_connect = Mock(side_effect=[psycopg.OperationalError("cold start"), fake_conn])

    monkeypatch.setattr(psycopg, "connect", mock_connect)

    result = connection.get_connection()

    # 2回目の接続結果が返ること
    assert result is fake_conn

    # 2回試行したこと（Mock が呼ばれた回数を自動で数えている）
    assert mock_connect.call_count == 2


def test_get_connection_raises_runtime_error_without_secret(
    monkeypatch: pytest.MonkeyPatch,
):
    """全試行が失敗したら RuntimeError になり、接続文字列が漏れないことを確認する。"""

    # メッセージに接続文字列を含めて、本物の失敗を再現する
    mock_connect = Mock(side_effect=psycopg.OperationalError(f"failed: {SECRET_URL}"))

    monkeypatch.setattr(psycopg, "connect", mock_connect)

    with pytest.raises(RuntimeError, match="DBに接続できませんでした") as exc_info:
        connection.get_connection()

    # 画面に出るメッセージにパスワードが含まれないこと
    assert "secret-password" not in str(exc_info.value)
