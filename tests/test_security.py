"""Regression tests for openspec/specs (security requirements)."""
import base64
import importlib.util
import json
import os

import pytest
from fastapi.testclient import TestClient

from app_asgi import app as asgi_app
from auth_pkg import create_jwt_token, verify_jwt_token

_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "app.py")
_spec = importlib.util.spec_from_file_location("flask_app_module", _path)
_module = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_module)

flask_client = _module.app.test_client()
asgi_client = TestClient(asgi_app)


def _b64(data):
    return base64.urlsafe_b64encode(json.dumps(data).encode()).decode().rstrip("=")


def _bearer(role):
    return {"Authorization": f"Bearer {create_jwt_token(role, roles=[role])}"}


@pytest.mark.parametrize("alg,signature", [("HS256", "forged"), ("none", "")])
def test_forged_token_is_rejected(alg, signature):
    token = ".".join([
        _b64({"alg": alg, "typ": "JWT"}),
        _b64({"user": "mallory", "roles": ["admin"], "iat": 0, "exp": 9999999999}),
        signature,
    ])
    assert verify_jwt_token(token) is None


def test_tampered_payload_is_rejected():
    header, _, signature = create_jwt_token("user", roles=["user"]).split(".")
    payload = _b64({"user": "user", "roles": ["admin"], "iat": 0, "exp": 9999999999})
    assert verify_jwt_token(f"{header}.{payload}.{signature}") is None


@pytest.mark.parametrize("path", ["/cache/clear", "/db/query"])
def test_flask_admin_endpoints(path):
    assert flask_client.post(path, json={}).status_code == 401
    assert flask_client.post(path, json={}, headers=_bearer("user")).status_code == 403


def test_asgi_cache_clear_needs_admin():
    assert asgi_client.post("/cache/clear").status_code in (401, 403)
    assert asgi_client.post("/cache/clear", headers=_bearer("user")).status_code == 403
    assert asgi_client.post("/cache/clear", headers=_bearer("admin")).status_code == 200


@pytest.mark.parametrize("body", [{"query": "SELECT 1"}, {"name": "DROP TABLE users"}])
def test_db_query_rejects_client_sql(body):
    response = flask_client.post("/db/query", json=body, headers=_bearer("admin"))
    assert response.status_code == 400


def test_info_does_not_expose_database_location():
    for data in (flask_client.get("/info").get_json(), asgi_client.get("/info").json()):
        assert not {"database_host", "database_port", "database_name"} & set(data)


@pytest.mark.parametrize("length,enabled", [(72, True), (73, False)])
def test_long_demo_password_does_not_stop_startup(monkeypatch, length, enabled):
    from auth_pkg import users

    monkeypatch.setattr(users, "DEMO_USERS", {})
    monkeypatch.setenv("DEMO_ADMIN_PASSWORD", "a" * length)
    monkeypatch.delenv("DEMO_USER_PASSWORD")
    users._init_demo_users()
    assert (users.authenticate_user("admin", "a" * length) is not None) == enabled


def test_metrics_do_not_echo_unknown_paths():
    flask_client.get('/no-such"path%0Ainjected')
    body = flask_client.get("/metrics").get_data(as_text=True)
    assert "no-such" not in body and 'path="other"' in body


@pytest.mark.parametrize("post", [
    lambda body: flask_client.post("/auth/login", json=body).status_code,
    lambda body: asgi_client.post("/auth/login", json=body).status_code,
], ids=["flask", "asgi"])
def test_repeated_failed_logins_are_throttled(post):
    from auth_pkg import throttle

    throttle.reset()
    try:
        wrong = {"username": "admin", "password": "wrong"}
        assert [post(wrong) for _ in range(throttle.MAX_FAILURES)] == [401] * throttle.MAX_FAILURES
        # blocked even with the right password
        assert post({"username": "admin", "password": os.environ["DEMO_ADMIN_PASSWORD"]}) == 429
    finally:
        throttle.reset()


@pytest.mark.parametrize("body", [{"username": {"a": 1}, "password": "x"}, {"username": "admin", "password": 123}])
def test_non_string_credentials_are_rejected(body):
    assert flask_client.post("/auth/login", json=body).status_code == 401
    assert asgi_client.post("/auth/login", json=body).status_code == 401


def test_one_locked_username_does_not_lock_out_others():
    from auth_pkg import throttle

    throttle.reset()
    try:
        for _ in range(throttle.MAX_FAILURES):
            throttle.record_failure("10.0.0.1", "admin")
        assert throttle.is_blocked("10.0.0.1", "admin")
        assert not throttle.is_blocked("10.0.0.1", "user")
        for i in range(throttle.MAX_CLIENT_FAILURES):
            throttle.record_failure("10.0.0.2", f"guess{i}")
        assert throttle.is_blocked("10.0.0.2", "user")
    finally:
        throttle.reset()


def test_llm_app_metrics_ignore_client_paths_and_bad_bodies():
    import llm_app

    client = llm_app.app.test_client()
    client.get('/nope"} injected 1')
    assert "injected" not in client.get("/metrics").get_data(as_text=True)
    assert client.post("/chat", data="not json", content_type="text/plain").status_code == 400
    assert client.post("/chat", json={"message": ["a"]}).status_code == 400
    assert client.post("/chat", json={"message": "x" * 70000}).status_code in (400, 413)
