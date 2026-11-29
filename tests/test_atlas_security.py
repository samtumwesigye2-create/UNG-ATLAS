import json
import pytest
from fastapi import HTTPException

import atlas_security


class FakeResponse:
    def __init__(self, body):
        self.body = body
    def __enter__(self):
        return self
    def __exit__(self, *args):
        return False
    def read(self):
        return json.dumps(self.body).encode()


def test_janus_permission_granted(monkeypatch):
    monkeypatch.setattr(
        atlas_security.urllib.request, "urlopen",
        lambda request, timeout: FakeResponse({
            "principal": {"id": "svc-test", "permissions": ["atlas.control.read"]}
        })
    )
    principal = atlas_security.require_permission(
        "atlas.control.read", "Bearer valid-test-token"
    )
    assert principal["id"] == "svc-test"


def test_janus_permission_denied(monkeypatch):
    monkeypatch.setattr(
        atlas_security.urllib.request, "urlopen",
        lambda request, timeout: FakeResponse({
            "principal": {"id": "svc-limited", "permissions": ["atlas.registry.read"]}
        })
    )
    with pytest.raises(HTTPException) as exc:
        atlas_security.require_permission(
            "atlas.control.write", "Bearer limited-token"
        )
    assert exc.value.status_code == 403


def test_missing_bearer_rejected():
    with pytest.raises(HTTPException) as exc:
        atlas_security.require_permission("atlas.control.read", None)
    assert exc.value.status_code == 401


def test_janus_outage_fails_closed(monkeypatch):
    def unavailable(*args, **kwargs):
        raise OSError("offline")
    monkeypatch.setattr(atlas_security.urllib.request, "urlopen", unavailable)
    with pytest.raises(HTTPException) as exc:
        atlas_security.require_permission(
            "atlas.control.read", "Bearer token"
        )
    assert exc.value.status_code == 503
