"""Researcher authentication and request-scoped authorization context.

The documented HTTP Basic contract (user ``researcher``, password from
``RESEARCHER_ACCESS_CODE``) remains available for compatibility. Named accounts
can be supplied through ``CVI_RESEARCHER_ACCOUNTS`` so simultaneous researchers
have distinct actors, roles, and optional tenant assignments.
"""

import base64
import hashlib
import hmac
import json
import os
from dataclasses import dataclass
from datetime import datetime, timezone
from secrets import compare_digest, token_bytes, token_urlsafe

from fastapi import HTTPException, Request

from .observability import get_request_id
from .tenancy import current_tenant_id, normalize_tenant_id


RESEARCHER_USERNAME = "researcher"
RESEARCHER_AUTH_REALM = "CVI Researcher"
RESEARCHER_ACCOUNTS_ENV = "CVI_RESEARCHER_ACCOUNTS"
LOCAL_UNAUTHENTICATED_ENV = "CVI_ALLOW_UNAUTHENTICATED_LOCAL"

WWW_AUTHENTICATE = (
    f'Basic realm="{RESEARCHER_AUTH_REALM}", charset="UTF-8"'
)


@dataclass(frozen=True)
class ResearcherContext:
    username: str
    tenant_id: str
    request_id: str = ""
    role: str = "researcher"


def basic_credentials(request: Request) -> tuple[str, str] | None:
    header = request.headers.get("authorization", "")
    scheme, _, encoded = header.partition(" ")

    if scheme.lower() != "basic" or not encoded:
        return None

    try:
        decoded = base64.b64decode(
            encoded,
            validate=True,
        ).decode("utf-8")
        username, password = decoded.split(":", 1)
    except (ValueError, UnicodeDecodeError):
        return None

    return username, password


def _configured_accounts() -> dict[str, dict]:
    """Parse optional named researcher accounts from the environment."""

    raw = os.getenv(RESEARCHER_ACCOUNTS_ENV)
    if not raw or not raw.strip():
        return {}

    try:
        configured = json.loads(raw)
    except (TypeError, ValueError):
        return {}

    if not isinstance(configured, dict):
        return {}

    accounts: dict[str, dict] = {}

    for username, spec in configured.items():
        if not isinstance(username, str) or not username:
            continue

        if isinstance(spec, str):
            password = spec
            role = "researcher"
            tenant_id = None
        elif isinstance(spec, dict):
            password = str(spec.get("password") or "")
            role = str(spec.get("role") or "researcher").strip().lower()
            tenant_id = spec.get("tenant_id")
        else:
            continue

        if not password:
            continue

        accounts[username] = {
            "password": password,
            "role": "admin" if role == "admin" else "researcher",
            "tenant_id": (
                normalize_tenant_id(tenant_id)
                if tenant_id
                else None
            ),
        }

    return accounts


def researcher_auth_configured() -> bool:
    return bool(
        os.getenv("RESEARCHER_ACCESS_CODE")
        or _configured_accounts()
        or demo_researcher_access_enabled()
    )


def local_unauthenticated_allowed() -> bool:
    """Only an explicit opt-in may bypass researcher auth on local sessions."""

    return os.getenv(LOCAL_UNAUTHENTICATED_ENV, "").strip().lower() in {
        "1",
        "true",
        "yes",
        "on",
    }


def demo_researcher_access_enabled() -> bool:
    return os.getenv("CVI_DEMO_RESEARCHER_ACCESS_ENABLED", "").strip().lower() in {
        "1",
        "true",
        "yes",
        "on",
    }


def _demo_int_env(name: str, default: int) -> int:
    try:
        return int(os.getenv(name, str(default)))
    except (TypeError, ValueError):
        return default


def demo_researcher_ttl_minutes() -> int:
    return max(1, _demo_int_env("CVI_DEMO_RESEARCHER_TTL_MINUTES", 30))


def demo_researcher_max_active() -> int:
    return max(1, _demo_int_env("CVI_DEMO_RESEARCHER_MAX_ACTIVE", 20))


def demo_researcher_max_sessions() -> int:
    return max(1, _demo_int_env("CVI_DEMO_RESEARCHER_MAX_SESSIONS", 1))


def demo_researcher_grace_minutes() -> int:
    return max(0, _demo_int_env("CVI_DEMO_RESEARCHER_GRACE_MINUTES", 10))


def hash_demo_password(password: str) -> str:
    salt = token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 200_000)
    return "pbkdf2_sha256$200000$" + base64.urlsafe_b64encode(salt).decode() + "$" + base64.urlsafe_b64encode(digest).decode()


def verify_demo_password(password: str, encoded: str) -> bool:
    try:
        scheme, iterations, salt_b64, digest_b64 = encoded.split("$", 3)
        if scheme != "pbkdf2_sha256":
            return False
        salt = base64.urlsafe_b64decode(salt_b64.encode())
        expected = base64.urlsafe_b64decode(digest_b64.encode())
        actual = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, int(iterations))
    except Exception:
        return False
    return hmac.compare_digest(actual, expected)


def _parse_iso(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _demo_account_active(account: dict, now: datetime) -> bool:
    expires_at = _parse_iso(account.get("expires_at"))
    if expires_at is None or expires_at <= now:
        return False
    if account.get("consumed_at"):
        # consumed accounts may still be within grace period for read-only access
        consumed_at = _parse_iso(account.get("consumed_at"))
        grace = demo_researcher_grace_minutes()
        if consumed_at is None:
            return False
        return now <= (consumed_at + __import__("datetime").timedelta(minutes=grace))
    return int(account.get("sessions_created") or 0) < int(account.get("max_sessions") or 1)


def generate_demo_credentials() -> tuple[str, str]:
    username = "demo_" + token_urlsafe(6).replace("-", "_").lower()
    password = token_urlsafe(18)
    return username, password


def authenticate_researcher(request: Request) -> ResearcherContext | None:
    """Return an authenticated context, or None when access is denied."""

    credentials = basic_credentials(request)

    if credentials is None:
        return None

    username, password = credentials
    accounts = _configured_accounts()
    account = accounts.get(username)

    if account and compare_digest(
        password.encode("utf-8"),
        account["password"].encode("utf-8"),
    ):
        tenant_id = account["tenant_id"] or current_tenant_id()

        return ResearcherContext(
            username=username,
            tenant_id=tenant_id,
            request_id=get_request_id() or "",
            role=account["role"],
        )

    access_code = os.getenv("RESEARCHER_ACCESS_CODE")

    if (
        access_code
        and username == RESEARCHER_USERNAME
        and compare_digest(
            password.encode("utf-8"),
            access_code.encode("utf-8"),
        )
    ):
        return ResearcherContext(
            username=username,
            tenant_id=current_tenant_id(),
            request_id=get_request_id() or "",
            role="admin",
        )

    if demo_researcher_access_enabled() and username.startswith("demo_"):
        try:
            from agent import read_model
            account = read_model.get_demo_researcher_account(username)
        except Exception:
            account = None
        now = datetime.now(timezone.utc)
        if account and verify_demo_password(password, account.get("password_hash") or "") and _demo_account_active(account, now):
            return ResearcherContext(
                username=account["username"],
                tenant_id=account["tenant_id"],
                request_id=get_request_id() or "",
                role="researcher",
            )

    return None


def deny_unconfigured() -> HTTPException:
    return HTTPException(
        status_code=503,
        detail="Researcher access is not configured.",
    )


def deny_unauthorized() -> HTTPException:
    return HTTPException(
        status_code=401,
        detail="Researcher access required.",
        headers={"WWW-Authenticate": WWW_AUTHENTICATE},
    )


async def require_researcher(request: Request) -> ResearcherContext:
    """FastAPI dependency for researcher-only endpoints."""

    if not researcher_auth_configured():
        raise deny_unconfigured()

    context = authenticate_researcher(request)

    if context is None:
        raise deny_unauthorized()

    return context


async def require_researcher_if_configured(request: Request):
    """Protect session creation unless local unauthenticated mode is explicit."""

    if not researcher_auth_configured():
        if local_unauthenticated_allowed():
            return None

        raise deny_unconfigured()

    return await require_researcher(request)
