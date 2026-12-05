"""Regression tests for Part C interactive and non-interactive reply confirmation."""

from __future__ import annotations

import io
from pathlib import Path

import pytest

from part_c.cli import main as cli_main
from part_c.db import DEFAULT_ORDERS_CSV, DEFAULT_TICKETS_CSV, build_database, get_connection


@pytest.fixture()
def reply_db(tmp_path: Path) -> Path:
    db_path = tmp_path / "reply_test.db"
    build_database(db_path, DEFAULT_ORDERS_CSV, DEFAULT_TICKETS_CSV)
    return db_path


def _count_sent(db_path: Path) -> int:
    conn = get_connection(db_path)
    try:
        return int(conn.execute("SELECT COUNT(*) FROM sent_replies").fetchone()[0])
    finally:
        conn.close()


@pytest.mark.parametrize("choice", ["a", "accept", " A ", "ACCEPT"])
def test_reply_interactive_explicit_accept_logs_unedited(
    reply_db: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], choice: str
) -> None:
    monkeypatch.setattr("builtins.input", lambda _prompt="": choice)
    rc = cli_main(["--db-path", str(reply_db), "reply", "T501"])
    assert rc == 0
    out = capsys.readouterr().out
    assert "[SIMULATED SEND] reply_id=1 ticket_id=T501 was_edited=0" in out
    assert _count_sent(reply_db) == 1


@pytest.mark.parametrize("choice", ["e", "edit"])
def test_reply_interactive_edit_logs_edited_text(
    reply_db: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], choice: str
) -> None:
    monkeypatch.setattr("builtins.input", lambda _prompt="": choice)
    monkeypatch.setattr("sys.stdin", io.StringIO("Edited grounded reply for Asha R\n"))
    rc = cli_main(["--db-path", str(reply_db), "reply", "T501"])
    assert rc == 0
    out = capsys.readouterr().out
    assert "[SIMULATED SEND] reply_id=1 ticket_id=T501 was_edited=1" in out

    conn = get_connection(reply_db)
    try:
        row = conn.execute("SELECT final_text, was_edited FROM sent_replies").fetchone()
        assert row["final_text"] == "Edited grounded reply for Asha R"
        assert row["was_edited"] == 1
    finally:
        conn.close()


@pytest.mark.parametrize("choice", ["", "   ", "c", "cancel", "C"])
def test_reply_empty_enter_or_cancel_never_logs(
    reply_db: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], choice: str
) -> None:
    monkeypatch.setattr("builtins.input", lambda _prompt="": choice)
    rc = cli_main(["--db-path", str(reply_db), "reply", "T501"])
    assert rc == 0
    assert "Cancelled; nothing logged." in capsys.readouterr().out
    assert _count_sent(reply_db) == 0


def test_reply_eof_fails_safely_without_logging(
    reply_db: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def raise_eof(_prompt: str = "") -> str:
        raise EOFError

    monkeypatch.setattr("builtins.input", raise_eof)
    rc = cli_main(["--db-path", str(reply_db), "reply", "T501"])
    assert rc == 2
    out = capsys.readouterr().out
    assert "--accept or --edit-text" in out
    assert _count_sent(reply_db) == 0


def test_reply_eof_during_inline_edit_fails_safely_without_logging(
    reply_db: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr("builtins.input", lambda _prompt="": "e")
    monkeypatch.setattr("sys.stdin", io.StringIO(""))
    rc = cli_main(["--db-path", str(reply_db), "reply", "T501"])
    assert rc == 2
    assert "nothing logged" in capsys.readouterr().out.lower()
    assert _count_sent(reply_db) == 0


def test_reply_unrecognized_choice_and_empty_edit_text_do_not_log(
    reply_db: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("builtins.input", lambda _prompt="": "yes")
    assert cli_main(["--db-path", str(reply_db), "reply", "T501"]) == 2
    assert _count_sent(reply_db) == 0

    assert cli_main(["--db-path", str(reply_db), "reply", "T501", "--edit-text", "   "]) == 2
    assert _count_sent(reply_db) == 0


def test_reply_non_interactive_flags_and_mutually_exclusive_guard(reply_db: Path) -> None:
    assert cli_main(["--db-path", str(reply_db), "reply", "T502", "--accept"]) == 0
    assert cli_main(["--db-path", str(reply_db), "reply", "T501", "--edit-text", "Custom reply"]) == 0
    assert _count_sent(reply_db) == 2

    with pytest.raises(SystemExit) as exc_info:
        cli_main(["--db-path", str(reply_db), "reply", "T501", "--accept", "--edit-text", "Conflict"])
    assert exc_info.value.code == 2
    assert _count_sent(reply_db) == 2
