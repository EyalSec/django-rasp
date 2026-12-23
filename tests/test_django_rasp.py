import base64
import json
import pickle
import subprocess

import pytest
from django.test import AsyncClient, Client, override_settings

from django_rasp import _guard


@pytest.fixture
def summaries():
    got = []
    with override_settings(RASP_ON_REQUEST=got.append):
        yield got
    _guard.uninstall()


def b64pickle(obj):
    return base64.b64encode(pickle.dumps(obj)).decode()


def test_report_mode_tags_command_with_request(summaries):
    r = Client().get("/ping", {"host": "8.8.8.8; id"}, HTTP_X_REQUEST_ID="req-42",
                     REMOTE_ADDR="10.1.2.3")
    assert r.status_code == 200 and r.content == b"rc=0"
    s = summaries[-1]
    assert s["method"] == "GET" and s["path"] == "/ping"
    assert s["client"] == "10.1.2.3" and s["request_id"] == "req-42"
    assert s["status"] == 200 and s["blocked"] is False
    rec = [x for x in s["records"] if x["category"] == "command"][0]
    assert rec["detail"] == "true 8.8.8.8; id"
    assert rec["request"] == {"method": "GET", "path": "/ping", "client": "10.1.2.3",
                              "request_id": "req-42"}
    assert "testapp.py" in rec["site"] and not rec["blocked"]


def test_report_mode_subprocess_eval_pickle(summaries):
    c = Client()
    assert c.get("/run", {"arg": "zz"}).status_code == 200
    assert c.get("/calc", {"expr": "6*7"}).content == b"42"
    assert c.get("/load", {"data": b64pickle(subprocess.CompletedProcess)}).status_code == 200
    cats = [{r["category"] for r in s["records"]} for s in summaries]
    assert "command" in cats[0]
    assert "code" in cats[1] and summaries[1]["records"][0]["detail"] == "6*7"
    assert "deserialization" in cats[2]
    assert any(r["detail"] == "subprocess.CompletedProcess" for r in summaries[2]["records"])
    assert summaries[0]["request_id"] != summaries[1]["request_id"]


@pytest.mark.parametrize("url,params", [
    ("/ping", {"host": "x; id"}),
    ("/run", {"arg": "x"}),
    ("/calc", {"expr": "__import__('os').getcwd()"}),
])
def test_block_mode_returns_403(summaries, url, params):
    with override_settings(RASP_MODE="block"):
        r = Client().get(url, params)
    assert r.status_code == 403
    assert b"Blocked by runtime protection" in r.content
    s = summaries[-1]
    assert s["blocked"] is True and s["status"] == 403
    assert s["records"][-1]["blocked"] is True
    assert s["request_id"] in r.content.decode()


def test_block_mode_pickle(summaries):
    with override_settings(RASP_MODE="block"):
        r = Client().get("/load", {"data": b64pickle(subprocess.CompletedProcess)},
                         HTTP_ACCEPT="application/json")
    assert r.status_code == 403
    assert r.json()["detail"] == "Blocked by runtime protection."


def test_block_categories_are_configurable(summaries):
    with override_settings(RASP_MODE="block", RASP_BLOCK=["code"]):
        c = Client()
        assert c.get("/ping", {"host": "x"}).status_code == 200   # reported only
        assert c.get("/calc", {"expr": "1"}).status_code == 403
    assert summaries[0]["blocked"] is False and summaries[0]["records"]


def test_allow_commands(summaries):
    with override_settings(RASP_MODE="block", RASP_ALLOW_COMMANDS=[r"^true$"]):
        assert Client().get("/ping", {"host": "x"}).status_code == 200


def test_view_can_handle_guard_blocked(summaries):
    with override_settings(RASP_MODE="block"):
        r = Client().get("/caught")
    assert r.content == b"handled"
    assert summaries[-1]["blocked"] is True


def test_block_applies_only_inside_requests(summaries):
    with override_settings(RASP_MODE="block"):
        Client().get("/whoami")
        assert subprocess.run(["true"]).returncode == 0  # outside a request


def test_env_configuration(summaries, monkeypatch):
    monkeypatch.setenv("RASP_MODE", "block")
    monkeypatch.setenv("RASP_BLOCK", "code")
    r = Client().get("/calc", {"expr": "1"})
    assert r.status_code == 403


def test_off_mode(summaries):
    with override_settings(RASP_MODE="off"):
        assert Client().get("/calc", {"expr": "2"}).content == b"2"
    assert summaries == []


def test_current_request_and_generated_id(summaries):
    r = Client().get("/whoami")
    rid = r.json()["request_id"]
    assert rid and len(rid) == 32 and summaries[-1]["request_id"] == rid


def test_log_file(tmp_path, summaries):
    log = tmp_path / "rasp.jsonl"
    with override_settings(RASP_LOG_FILE=str(log)):
        Client().get("/calc", {"expr": "3"})
    line = json.loads(log.read_text().splitlines()[0])
    assert line["category"] == "code" and line["request"]["path"] == "/calc"




def test_async_view_and_middleware(summaries):
    import asyncio

    async def go():
        with override_settings(RASP_MODE="block"):
            ok = await AsyncClient().get("/whoami")
            bad = await AsyncClient().get("/acalc", {"expr": "1"})
        return ok, bad

    ok, bad = asyncio.run(go())
    assert ok.status_code == 200 and bad.status_code == 403
    assert summaries[-1]["path"] == "/acalc" and summaries[-1]["blocked"] is True
