"""
Authentication service — JWT-based login for the Professional Portal.
Uses stdlib-only HMAC-SHA256 for JWT and SHA-256 + salt for password hashing.
No external dependencies (PyJWT/passlib/bcrypt not required).
"""
import os
import hmac
import hashlib
import secrets
import base64
import json
import time
from datetime import datetime, timedelta
from typing import Optional, Dict, Any

from fastapi import HTTPException


# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------
SECRET_KEY = os.getenv("JWT_SECRET_KEY", "orchestrator-dev-secret-change-in-production")
ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("TOKEN_EXPIRE_MINUTES", "480"))  # 8 hours


# ---------------------------------------------------------------------------
# JWT implementation (HMAC-SHA256, stdlib only)
# ---------------------------------------------------------------------------

def _b64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64url_decode(s: str) -> bytes:
    s += "=" * (4 - len(s) % 4)
    return base64.urlsafe_b64decode(s)


def _create_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    """Create a JWT token using HMAC-SHA256."""
    header = {"alg": "HS256", "typ": "JWT"}
    payload = data.copy()
    expire = time.time() + (expires_delta or timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)).total_seconds()
    payload["exp"] = expire

    h = _b64url_encode(json.dumps(header, separators=(",", ":")).encode())
    p = _b64url_encode(json.dumps(payload, separators=(",", ":")).encode())
    signing_input = f"{h}.{p}"
    sig = hmac.new(SECRET_KEY.encode(), signing_input.encode(), hashlib.sha256).digest()
    return f"{signing_input}.{_b64url_encode(sig)}"


def decode_token(token: str) -> dict:
    """Decode and validate a JWT. Raises HTTPException on failure."""
    try:
        parts = token.split(".")
        if len(parts) != 3:
            raise ValueError("Bad token format")

        signing_input = f"{parts[0]}.{parts[1]}"
        expected_sig = hmac.new(SECRET_KEY.encode(), signing_input.encode(), hashlib.sha256).digest()
        actual_sig = _b64url_decode(parts[2])

        if not hmac.compare_digest(expected_sig, actual_sig):
            raise HTTPException(status_code=401, detail="Invalid token.")

        payload = json.loads(_b64url_decode(parts[1]))

        if payload.get("exp", 0) < time.time():
            raise HTTPException(status_code=401, detail="Token has expired. Please log in again.")

        return payload
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(status_code=401, detail="Invalid token.")


# ---------------------------------------------------------------------------
# Password hashing (SHA-256 + random salt — stdlib only)
# ---------------------------------------------------------------------------

def _hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    h = hashlib.sha256((salt + password).encode()).hexdigest()
    return f"{salt}${h}"


def _verify_password(plain: str, stored: str) -> bool:
    salt, expected = stored.split("$", 1)
    h = hashlib.sha256((salt + plain).encode()).hexdigest()
    return hmac.compare_digest(h, expected)


# ---------------------------------------------------------------------------
# In-memory user store  (swap for DB in production)
# ---------------------------------------------------------------------------
_users: Dict[str, Dict[str, Any]] = {}


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def register_user(
    email: str,
    password: str,
    full_name: str,
    role: str,
    registration_number: str = "",
    registration_body: str = "",
    phone: str = "",
) -> Dict[str, Any]:
    """Register a new user. Returns user info + JWT token."""
    if email in _users:
        raise HTTPException(status_code=400, detail="Email already registered.")

    user_id = f"USR-{secrets.token_hex(4).upper()}"
    _users[email] = {
        "id": user_id,
        "email": email,
        "full_name": full_name,
        "role": role,
        "registration_number": registration_number,
        "registration_body": registration_body,
        "phone": phone,
        "password_hash": _hash_password(password),
        "verified": False,
        "created_at": datetime.utcnow().isoformat(),
    }

    token = _create_access_token({"sub": email, "role": role, "user_id": user_id})

    return {
        "id": user_id,
        "email": email,
        "full_name": full_name,
        "role": role,
        "token": token,
        "verified": False,
    }


def login_user(email: str, password: str) -> Dict[str, Any]:
    """Authenticate and return a JWT token."""
    user = _users.get(email)
    if not user or not _verify_password(password, user["password_hash"]):
        raise HTTPException(status_code=401, detail="Invalid email or password.")

    token = _create_access_token({
        "sub": email,
        "role": user["role"],
        "user_id": user["id"],
    })

    return {
        "id": user["id"],
        "email": user["email"],
        "full_name": user["full_name"],
        "role": user["role"],
        "token": token,
        "verified": user["verified"],
    }


def get_current_user(token: str) -> Dict[str, Any]:
    """Validate token and return user profile."""
    payload = decode_token(token)
    email = payload.get("sub")
    user = _users.get(email)
    if not user:
        raise HTTPException(status_code=401, detail="User not found.")
    return {
        "id": user["id"],
        "email": user["email"],
        "full_name": user["full_name"],
        "role": user["role"],
        "verified": user["verified"],
        "registration_number": user["registration_number"],
        "registration_body": user["registration_body"],
        "phone": user["phone"],
    }


# ---------------------------------------------------------------------------
# Demo seed users — pre-populated for testing
# ---------------------------------------------------------------------------

def seed_demo_users():
    """Create demo accounts for each professional role so the app is testable."""
    demo_accounts = [
        {
            "email": "architect@demo.ug",
            "password": "demo1234",
            "full_name": "Alice Nakato (Architect)",
            "role": "architect",
            "registration_number": "AAU/2022/0187",
            "registration_body": "AAU",
            "phone": "+256-700-100-001",
        },
        {
            "email": "engineer@demo.ug",
            "password": "demo1234",
            "full_name": "Brian Okello (Structural Engineer)",
            "role": "structural_engineer",
            "registration_number": "UIE/2020/0342",
            "registration_body": "UIE",
            "phone": "+256-700-100-002",
        },
        {
            "email": "qs@demo.ug",
            "password": "demo1234",
            "full_name": "Catherine Auma (Quantity Surveyor)",
            "role": "quantity_surveyor",
            "registration_number": "AIQS/2021/0089",
            "registration_body": "AIQS-Uganda",
            "phone": "+256-700-100-003",
        },
        {
            "email": "foreman@demo.ug",
            "password": "demo1234",
            "full_name": "David Ssemakula (Foreman)",
            "role": "foreman",
            "registration_number": "NCTPE/2019/1204",
            "registration_body": "NCTPE",
            "phone": "+256-700-100-004",
        },
        {
            "email": "owner@demo.ug",
            "password": "demo1234",
            "full_name": "Emma Birungi (Owner/Contractor)",
            "role": "owner",
            "registration_number": "",
            "registration_body": "",
            "phone": "+256-700-100-005",
        },
    ]

    for acct in demo_accounts:
        if acct["email"] not in _users:
            register_user(**acct)
            # Auto-verify demo users
            _users[acct["email"]]["verified"] = True
