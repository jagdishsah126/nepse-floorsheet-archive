import pytest
import requests

from nepse_archive import client as client_module


class FakeResponse:
    def __init__(self, status_code=200, payload=None, text=""):
        self.status_code = status_code
        self._payload = payload if payload is not None else {"floorsheets": {"content": []}}
        self.text = text or ("UNAUTHORIZED" if status_code == 401 else "not found")

    def json(self):
        if self.text == "malformed":
            raise ValueError("bad json")
        return self._payload

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(f"HTTP {self.status_code}", response=self)


def test_transient_404_is_retried(monkeypatch):
    responses = [FakeResponse(404), FakeResponse(404), FakeResponse(200, {"ok": True})]
    calls = []
    nepc = client_module.NepseClient()
    monkeypatch.setattr(nepc, "get_floorsheet_payload_id", lambda: 123)
    monkeypatch.setattr(client_module.time, "sleep", lambda _: None)

    def fake_post(url, json, headers, timeout):
        calls.append(json["id"])
        return responses.pop(0)

    monkeypatch.setattr(nepc.session, "post", fake_post)
    assert nepc.get_floorsheet_page(page=0, page_retries=4) == {"ok": True}
    assert len(calls) == 3


def test_401_forces_reauthentication(monkeypatch):
    responses = [FakeResponse(401), FakeResponse(200, {"ok": True})]
    refreshed = []
    nepc = client_module.NepseClient()
    monkeypatch.setattr(nepc, "get_floorsheet_payload_id", lambda: 456)
    monkeypatch.setattr(nepc, "authenticate", lambda force_refresh=False: refreshed.append(force_refresh))
    monkeypatch.setattr(client_module.time, "sleep", lambda _: None)
    monkeypatch.setattr(nepc.session, "post", lambda *a, **kw: responses.pop(0))

    assert nepc.get_floorsheet_page(page=5, page_retries=3) == {"ok": True}
    assert refreshed.count(True) == 1
    assert refreshed[-1] is True


def test_persistent_404_raises_http_error(monkeypatch):
    nepc = client_module.NepseClient()
    monkeypatch.setattr(nepc, "get_floorsheet_payload_id", lambda: 789)
    monkeypatch.setattr(client_module.time, "sleep", lambda _: None)
    monkeypatch.setattr(nepc.session, "post", lambda *a, **kw: FakeResponse(404))

    with pytest.raises(requests.HTTPError):
        nepc.get_floorsheet_page(page=1, page_retries=3)
