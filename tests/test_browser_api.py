import json
import time

import pytest

from oncall.browser_api import (
    API_PREFIX,
    ApiResult,
    BrowserApiFacade,
    DemoIdentityResolver,
    create_app,
    sign_demo_identity,
)


SIGNING_SECRET = "test-demo-identity-secret-that-is-long-enough"


def _identity(*, actor_id="engineer-7", name="Avery Engineer", roles=None, expires_in=60):
    return sign_demo_identity(
        {
            "actorId": actor_id,
            "displayName": name,
            "roles": roles or ["viewer"],
            "exp": time.time() + expires_in,
        },
        SIGNING_SECRET,
    )


def _request(app, path, *, method="GET", identity=None):
    captured = {}
    environ = {"REQUEST_METHOD": method, "PATH_INFO": path}
    if identity is not None:
        environ["HTTP_X_DEMO_IDENTITY"] = identity

    def start_response(status, headers):
        captured["status"] = status
        captured["headers"] = dict(headers)

    body = b"".join(app(environ, start_response))
    return captured, json.loads(body)


def test_session_returns_verified_actor_in_v1_envelope():
    captured, body = _request(create_app(signing_secret=SIGNING_SECRET), f"{API_PREFIX}/session", identity=_identity())

    assert captured["status"] == "200 OK"
    assert captured["headers"]["Content-Type"] == "application/json; charset=utf-8"
    assert captured["headers"]["X-Request-Id"] == body["meta"]["requestId"]
    assert body["apiVersion"] == "v1"
    assert body["data"]["actor"] == {
        "actorId": "engineer-7",
        "displayName": "Avery Engineer",
        "roles": ["viewer"],
    }
    assert body["meta"]["generatedAt"].endswith("Z")


def test_unsigned_or_tampered_identity_returns_standard_unauthenticated_problem():
    captured, body = _request(
        create_app(signing_secret=SIGNING_SECRET),
        f"{API_PREFIX}/session",
        identity="eyJhY3RvcklkIjoic3Bvb2ZlZCJ9.invalid-signature",
    )

    assert captured["status"] == "401 Unauthorized"
    assert captured["headers"]["X-Request-Id"] == body["error"]["requestId"]
    assert body == {
        "apiVersion": "v1",
        "error": {
            "code": "UNAUTHENTICATED",
            "message": "The demo identity signature is invalid.",
            "retryable": False,
            "requestId": body["error"]["requestId"],
        },
    }


def test_expired_signed_identity_is_rejected_by_the_server():
    captured, body = _request(
        create_app(signing_secret=SIGNING_SECRET),
        f"{API_PREFIX}/session",
        identity=_identity(expires_in=-1),
    )

    assert captured["status"] == "401 Unauthorized"
    assert body["error"]["code"] == "UNAUTHENTICATED"
    assert body["error"]["retryable"] is False


def test_registered_route_enforces_the_verified_role_and_wraps_success():
    app = BrowserApiFacade(DemoIdentityResolver(SIGNING_SECRET))
    app.add_route(
        "GET",
        f"{API_PREFIX}/protected-fixture",
        lambda request: ApiResult(data={"actor": request.actor.actor_id}, correlation_id="corr_fixture"),
        required_roles=("on_call",),
    )

    denied, denied_body = _request(app, f"{API_PREFIX}/protected-fixture", identity=_identity(roles=["viewer"]))
    accepted, accepted_body = _request(app, f"{API_PREFIX}/protected-fixture", identity=_identity(roles=["on_call"]))

    assert denied["status"] == "403 Forbidden"
    assert denied_body["error"]["code"] == "FORBIDDEN"
    assert accepted["status"] == "200 OK"
    assert accepted_body["data"] == {"actor": "engineer-7"}
    assert accepted_body["meta"]["correlationId"] == "corr_fixture"


def test_facade_rejects_mcp_or_generic_tool_route_registration():
    app = BrowserApiFacade(DemoIdentityResolver(SIGNING_SECRET))

    with pytest.raises(ValueError, match="cannot expose MCP"):
        app.add_route("POST", f"{API_PREFIX}/mcp/tools", lambda request: {})


def test_unknown_browser_api_route_uses_standard_not_found_problem():
    captured, body = _request(create_app(signing_secret=SIGNING_SECRET), f"{API_PREFIX}/mcp/tools")

    assert captured["status"] == "404 Not Found"
    assert body["apiVersion"] == "v1"
    assert body["error"]["code"] == "NOT_FOUND"
    assert "mcp" not in body["error"]["message"].lower()


def test_app_fails_closed_without_a_server_identity_secret(monkeypatch):
    monkeypatch.delenv("BROWSER_API_DEV_IDENTITY_SECRET", raising=False)

    with pytest.raises(RuntimeError, match="BROWSER_API_DEV_IDENTITY_SECRET"):
        create_app()
