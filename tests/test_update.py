import asyncio

from kitsmith import update


def notice(tmp_path, latest, current="0.1.0", now=1000.0, calls=None):
    def fetch():
        if calls is not None:
            calls.append(1)
        if isinstance(latest, Exception):
            raise latest
        return latest

    return update.update_notice(current, fetch=fetch, cache=tmp_path / "update.json", now=now, enabled=True)


def test_a_newer_release_names_both_versions_and_the_update_command(tmp_path):
    text = notice(tmp_path, "v0.2.0")
    assert "0.2.0" in text and "0.1.0" in text
    assert "uv tool install --python 3.12 --reinstall git+https://github.com/eliranchayo/kitsmith" in text


def test_no_notice_when_this_is_the_latest_or_newer(tmp_path):
    assert notice(tmp_path, "v0.1.0") is None
    assert notice(tmp_path / "b", "v0.0.9") is None


def test_github_is_asked_at_most_once_a_day(tmp_path):
    calls = []
    notice(tmp_path, "v0.2.0", now=1000.0, calls=calls)
    assert notice(tmp_path, "v0.2.0", now=1000.0 + 3600, calls=calls) is not None  # from the cache
    assert len(calls) == 1
    notice(tmp_path, "v0.2.0", now=1000.0 + 25 * 3600, calls=calls)
    assert len(calls) == 2


def test_no_network_means_no_notice_and_no_error(tmp_path):
    assert notice(tmp_path, OSError("offline")) is None


def test_the_check_can_be_turned_off(tmp_path, monkeypatch):
    calls = []
    monkeypatch.setenv("KITSMITH_NO_UPDATE_CHECK", "1")
    out = update.update_notice("0.1.0", fetch=lambda: calls.append(1) or "v9.0.0", cache=tmp_path / "u.json")
    assert out is None and calls == []


def test_the_cli_prints_the_notice_after_the_command(monkeypatch, capsys):
    from kitsmith.cli import main

    monkeypatch.setattr(update, "update_notice", lambda current: "Kitsmith 9.0.0 is out")
    main(["status"])
    assert capsys.readouterr().out.rstrip().endswith("Kitsmith 9.0.0 is out")


def test_mcp_replies_carry_the_notice_for_the_agent(monkeypatch):
    from kitsmith import mcp_server

    monkeypatch.setattr(update, "update_notice", lambda current: "Kitsmith 9.0.0 is out")
    reply = asyncio.run(mcp_server.status())
    assert reply["update_available"] == "Kitsmith 9.0.0 is out"
