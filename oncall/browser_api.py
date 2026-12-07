"""Versioned, browser-safe WSGI façade for the Incident Command Console.

This module is deliberately independent of the MCP server.  It owns JSON
response envelopes, request IDs, and signed demo identity verification while
screen-specific API routes are added incrementally.
"""
from __future__ import annotations

import base64
import binascii
import hashlib
import hmac
import json
import math
import os
import time
import uuid
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import datetime, timezone
from http import HTTPStatus
from typing import Any

from .audit import redact_response

API_VERSION = "v1"
API_PREFIX = f"/api/{API_VERSION}"
SESSION_PATH = f"{API_PREFIX}/session"
DEMO_IDENTITY_HEADER = "X-Demo-Identity"
DEMO_IDENTITY_WSGI_KEY = "HTTP_X_DEMO_IDENTITY"
DEMO_IDENTITY_SECRET_ENV = "BROWSER_API_DEV_IDENTITY_SECRET"

ROLE_VIEWER = "viewer"
ROLE_ON_CALL = "on_call"
ROLE_DEMO_ADMIN = "demo_admin"
ROLE_VOICE_SERVICE = "voice_service"
VALID_ROLES = frozenset({ROLE_VIEWER, ROLE_ON_CALL, ROLE_DEMO_ADMIN, ROLE_VOICE_SERVICE})
PROHIBITED_ROUTE_SEGMENTS = frozenset({"mcp", "tools", "kubectl"})

ERROR_STATUS: dict[str, int] = {
    "UNAUTHENTICATED": HTTPStatus.UNAUTHORIZED,
    "FORBIDDEN": HTTPStatus.FORBIDDEN,
    "NOT_FOUND": HTTPStatus.NOT_FOUND,
    "CONFLICT": HTTPStatus.CONFLICT,
    "VALIDATION_FAILED": HTTPStatus.BAD_REQUEST,
    "DEMO_MODE_DISABLED": HTTPStatus.FORBIDDEN,
    "POLICY_BLOCKED": HTTPStatus.FORBIDDEN,
    "VOICE_APPROVAL_REQUIRED": HTTPStatus.FORBIDDEN,
    "REPLAY_UNAVAILABLE": HTTPStatus.SERVICE_UNAVAILABLE,
    "UPSTREAM_UNAVAILABLE": HTTPStatus.SERVICE_UNAVAILABLE,
    "STALE_STATE": HTTPStatus.CONFLICT,
}


@dataclass(frozen=True)
class Actor:
    """Identity resolved by the server from a signed development credential."""

    actor_id: str
    display_name: str
    roles: frozenset[str]

    def as_public_dto(self) -> dict[str, Any]:
        return {
            "actorId": self.actor_id,
            "displayName": self.display_name,
            "roles": sorted(self.roles),
        }


@dataclass(frozen=True)
class ApiRequest:
    """Normalized request information given to registered façade handlers."""

    method: str
    path: str
    request_id: str
    actor: Actor | None
    environ: Mapping[str, Any]


@dataclass(frozen=True)
class ApiResult:
    """A successful handler result before it is wrapped in the API envelope."""

    data: Mapping[str, Any]
    status: int = HTTPStatus.OK
    correlation_id: str | None = None


@dataclass(frozen=True)
class _Route:
    handler: Callable[[ApiRequest], ApiResult | Mapping[str, Any]]
    required_roles: frozenset[str]


class ApiError(Exception):
    """A client-safe failure that the façade serializes as an ApiProblem."""

    def __init__(
        self,
        code: str,
        message: str,
        *,
        retryable: bool = False,
        correlation_id: str | None = None,
        details: Mapping[str, str | int | bool] | None = None,
    ) -> None:
        if code not in ERROR_STATUS:
            raise ValueError(f"Unsupported API error code: {code}")
        super().__init__(message)
        self.code = code
        self.message = message
        self.retryable = retryable
        self.correlation_id = correlation_id
        self.details = dict(details) if details else None

    @property
    def status(self) -> int:
        return int(ERROR_STATUS[self.code])


class DemoIdentityResolver:
    """Verifies expiring HMAC-signed demo identity credentials on the server."""

    def __init__(self, signing_secret: str | bytes) -> None:
        if isinstance(signing_secret, str):
            signing_secret = signing_secret.encode("utf-8")
        if len(signing_secret) < 32:
            raise ValueError("Demo identity signing secret must be at least 32 bytes.")
        self._signing_secret = signing_secret

    @classmethod
    def from_environment(cls) -> "DemoIdentityResolver":
        secret = os.environ.get(DEMO_IDENTITY_SECRET_ENV)
        if not secret:
            raise RuntimeError(
                f"{DEMO_IDENTITY_SECRET_ENV} must be configured before starting the Browser API."
            )
        return cls(secret)

    def resolve(self, environ: Mapping[str, Any]) -> Actor:
        token = environ.get(DEMO_IDENTITY_WSGI_KEY)
        if not isinstance(token, str) or not token:
            raise ApiError("UNAUTHENTICATED", "A signed demo identity is required.")

        payload_part, separator, signature_part = token.partition(".")
        if not separator or not payload_part or not signature_part:
            raise ApiError("UNAUTHENTICATED", "The demo identity is malformed.")

        try:
            expected_signature = _b64url_encode(
                hmac.new(self._signing_secret, payload_part.encode("ascii"), hashlib.sha256).digest()
            )
        except UnicodeEncodeError:
            raise ApiError("UNAUTHENTICATED", "The demo identity is malformed.") from None
        if not hmac.compare_digest(signature_part, expected_signature):
            raise ApiError("UNAUTHENTICATED", "The demo identity signature is invalid.")

        try:
            payload = json.loads(_b64url_decode(payload_part).decode("utf-8"))
        except (UnicodeDecodeError, ValueError, json.JSONDecodeError, binascii.Error):
            raise ApiError("UNAUTHENTICATED", "The demo identity is malformed.") from None
        return _actor_from_claims(payload)


def sign_demo_identity(claims: Mapping[str, Any], signing_secret: str | bytes) -> str:
    """Create a signed development credential for server-side demo setup and tests.

    This is not a browser endpoint. The signing secret remains server-side.
    """
    if isinstance(signing_secret, str):
        signing_secret = signing_secret.encode("utf-8")
    payload = _b64url_encode(json.dumps(dict(claims), separators=(",", ":"), sort_keys=True).encode("utf-8"))
    signature = hmac.new(signing_secret, payload.encode("ascii"), hashlib.sha256).digest()
    return f"{payload}.{_b64url_encode(signature)}"


def require_roles(actor: Actor, *roles: str) -> None:
    """Raise a standard problem when the verified actor lacks a required role."""
    if not actor.roles.intersection(roles):
        raise ApiError("FORBIDDEN", "The signed-in actor is not permitted to perform this action.")


class BrowserApiFacade:
    """WSGI façade that applies the v1 API contract to registered safe routes."""

    def __init__(self, identity_resolver: DemoIdentityResolver) -> None:
        self._identity_resolver = identity_resolver
        self._routes: dict[tuple[str, str], _Route] = {}
        self.add_route("GET", SESSION_PATH, self._session, required_roles=VALID_ROLES)

    @property
    def registered_routes(self) -> tuple[tuple[str, str], ...]:
        """Return safe route definitions without exposing operational capabilities."""
        return tuple(sorted(self._routes))

    def add_route(
        self,
        method: str,
        path: str,
        handler: Callable[[ApiRequest], ApiResult | Mapping[str, Any]],
        *,
        required_roles: frozenset[str] | set[str] | tuple[str, ...] = (),
    ) -> None:
        normalized_method = method.upper()
        if not path.startswith(f"{API_PREFIX}/"):
            raise ValueError(f"Browser API routes must be under {API_PREFIX}/.")
        path_segments = frozenset(segment.lower() for segment in path.split("/") if segment)
        if path_segments.intersection(PROHIBITED_ROUTE_SEGMENTS):
            raise ValueError("Browser API routes cannot expose MCP, generic tools, or kubectl.")
        normalized_roles = frozenset(required_roles)
        if not normalized_roles.issubset(VALID_ROLES):
            raise ValueError("Route requires an unknown role.")
        key = (normalized_method, path)
        if key in self._routes:
            raise ValueError(f"Route already registered: {normalized_method} {path}")
        self._routes[key] = _Route(handler=handler, required_roles=normalized_roles)

    def __call__(self, environ: Mapping[str, Any], start_response: Callable[..., Any]) -> list[bytes]:
        request_id = _new_request_id()
        try:
            method = str(environ.get("REQUEST_METHOD", "GET")).upper()
            path = str(environ.get("PATH_INFO", ""))
            route = self._routes.get((method, path))
            if route is None:
                raise ApiError("NOT_FOUND", "The requested Browser API resource was not found.")

            actor = self._identity_resolver.resolve(environ)
            if route.required_roles:
                require_roles(actor, *route.required_roles)
            request = ApiRequest(method=method, path=path, request_id=request_id, actor=actor, environ=environ)
            result = route.handler(request)
            if isinstance(result, ApiResult):
                api_result = result
            elif isinstance(result, Mapping):
                api_result = ApiResult(data=result)
            else:
                raise TypeError("Browser API handlers must return ApiResult or a mapping.")
            return _success_response(start_response, request_id, api_result)
        except ApiError as error:
            return _problem_response(start_response, request_id, error)
        except Exception:
            # Internal details must never cross the browser trust boundary.
            return _problem_response(
                start_response,
                request_id,
                ApiError("UPSTREAM_UNAVAILABLE", "The Browser API is temporarily unavailable.", retryable=True),
            )

    @staticmethod
    def _session(request: ApiRequest) -> Mapping[str, Any]:
        assert request.actor is not None
        return {"actor": request.actor.as_public_dto()}


def create_app(*, signing_secret: str | bytes | None = None) -> BrowserApiFacade:
    """Build the v1 façade, failing closed when demo identity verification is absent."""
    resolver = (
        DemoIdentityResolver(signing_secret)
        if signing_secret is not None
        else DemoIdentityResolver.from_environment()
    )
    return BrowserApiFacade(resolver)


def _actor_from_claims(payload: Any) -> Actor:
    if not isinstance(payload, dict):
        raise ApiError("UNAUTHENTICATED", "The demo identity is malformed.")

    actor_id = payload.get("actorId")
    display_name = payload.get("displayName")
    roles = payload.get("roles")
    expires_at = payload.get("exp")
    if (
        not _valid_text(actor_id, 128)
        or not _valid_text(display_name, 128)
        or not isinstance(roles, list)
        or not roles
        or not all(isinstance(role, str) and role in VALID_ROLES for role in roles)
        or len(roles) != len(set(roles))
        or not isinstance(expires_at, (int, float))
        or isinstance(expires_at, bool)
        or not math.isfinite(expires_at)
        or expires_at <= time.time()
    ):
        raise ApiError("UNAUTHENTICATED", "The demo identity is invalid or expired.")
    return Actor(actor_id=actor_id, display_name=display_name, roles=frozenset(roles))


def _valid_text(value: Any, maximum_length: int) -> bool:
    return (
        isinstance(value, str)
        and bool(value.strip())
        and len(value) <= maximum_length
        and not any(character in value for character in "\r\n\x00")
    )


def _success_response(
    start_response: Callable[..., Any], request_id: str, result: ApiResult
) -> list[bytes]:
    meta: dict[str, Any] = {"requestId": request_id, "generatedAt": _utc_timestamp()}
    if result.correlation_id is not None:
        meta["correlationId"] = result.correlation_id
    return _json_response(
        start_response,
        int(result.status),
        {"apiVersion": API_VERSION, "data": redact_response(result.data), "meta": meta},
        request_id,
    )


def _problem_response(
    start_response: Callable[..., Any], request_id: str, error: ApiError
) -> list[bytes]:
    problem: dict[str, Any] = {
        "code": error.code,
        "message": error.message,
        "retryable": error.retryable,
        "requestId": request_id,
    }
    if error.correlation_id is not None:
        problem["correlationId"] = error.correlation_id
    if error.details is not None:
        problem["details"] = redact_response(error.details)
    return _json_response(start_response, error.status, {"apiVersion": API_VERSION, "error": problem}, request_id)


def _json_response(
    start_response: Callable[..., Any], status: int, body: Mapping[str, Any], request_id: str
) -> list[bytes]:
    encoded = json.dumps(body, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    start_response(
        f"{status} {HTTPStatus(status).phrase}",
        [
            ("Content-Type", "application/json; charset=utf-8"),
            ("Content-Length", str(len(encoded))),
            ("X-Request-Id", request_id),
            ("Cache-Control", "no-store"),
        ],
    )
    return [encoded]


def _new_request_id() -> str:
    return f"req_{uuid.uuid4().hex}"


def _utc_timestamp() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def _b64url_encode(value: bytes) -> str:
    return base64.urlsafe_b64encode(value).rstrip(b"=").decode("ascii")


def _b64url_decode(value: str) -> bytes:
    return base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))
