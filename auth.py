"""Local user authentication with salted PBKDF2 password hashing."""

from __future__ import annotations

import hashlib
import hmac
import json
from pathlib import Path
import re
import secrets
from typing import Any

DEFAULT_AUTH_PATH = Path(__file__).resolve().parent / "data" / "auth_users.json"
PBKDF2_ITERATIONS = 120_000


def _hash_password(password: str, salt_hex: str | None = None) -> tuple[str, str]:
    """Hash a password with PBKDF2-HMAC-SHA256 and return (salt_hex, hash_hex)."""
    salt = bytes.fromhex(salt_hex) if salt_hex else secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt,
        PBKDF2_ITERATIONS,
    )
    return salt.hex(), digest.hex()


def _verify_password(password: str, salt_hex: str, expected_hash_hex: str) -> bool:
    """Verify a plaintext password against a stored salt and hash."""
    _, actual_hash = _hash_password(password, salt_hex=salt_hex)
    return hmac.compare_digest(actual_hash, expected_hash_hex)


def normalize_username(username: str) -> str:
    """Normalize a username to safe lowercase alphanumeric/underscore characters."""
    cleaned = re.sub(r"[^a-zA-Z0-9_.-]", "", username.strip().lower())
    return cleaned


def _seed_default_users() -> dict[str, dict[str, Any]]:
    """Create a default demo account for immediate testing."""
    salt_hex, hash_hex = _hash_password("pantry123")
    return {
        "demo": {
            "username": "demo",
            "display_name": "Chef Demo",
            "salt": salt_hex,
            "password_hash": hash_hex,
        }
    }


def load_users(path: Path = DEFAULT_AUTH_PATH) -> dict[str, dict[str, Any]]:
    """Load user accounts from disk, seeding the demo account on first run."""
    if not path.exists():
        users = _seed_default_users()
        save_users(users, path)
        return users
    try:
        parsed = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(parsed, dict) and parsed:
            return parsed
    except (OSError, json.JSONDecodeError):
        pass
    users = _seed_default_users()
    save_users(users, path)
    return users


def save_users(users: dict[str, dict[str, Any]], path: Path = DEFAULT_AUTH_PATH) -> None:
    """Persist user accounts safely to disk."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(users, indent=2), encoding="utf-8")


def authenticate_user(
    username: str,
    password: str,
    path: Path = DEFAULT_AUTH_PATH,
) -> tuple[bool, str, dict[str, Any] | None]:
    """Validate credentials and return (ok, message, user_record)."""
    norm_user = normalize_username(username)
    if not norm_user or not password:
        return False, "Please enter both username and password.", None

    users = load_users(path)
    record = users.get(norm_user)
    if not record:
        return False, "Invalid username or password.", None

    if not _verify_password(password, record.get("salt", ""), record.get("password_hash", "")):
        return False, "Invalid username or password.", None

    return True, f"Welcome back, {record.get('display_name', norm_user)}!", record


def register_user(
    username: str,
    display_name: str,
    password: str,
    confirm_password: str,
    path: Path = DEFAULT_AUTH_PATH,
) -> tuple[bool, str, dict[str, Any] | None]:
    """Register a new user account and return (ok, message, user_record)."""
    norm_user = normalize_username(username)
    clean_display = " ".join(display_name.strip().split()) or norm_user

    if len(norm_user) < 3:
        return False, "Username must be at least 3 characters (letters, numbers, _, ., -).", None
    if len(password) < 6:
        return False, "Password must be at least 6 characters long.", None
    if password != confirm_password:
        return False, "Passwords do not match.", None

    users = load_users(path)
    if norm_user in users:
        return False, f"Username '{norm_user}' is already taken.", None

    salt_hex, hash_hex = _hash_password(password)
    record = {
        "username": norm_user,
        "display_name": clean_display,
        "salt": salt_hex,
        "password_hash": hash_hex,
    }
    users[norm_user] = record
    save_users(users, path)
    return True, f"Account created! Welcome, {clean_display}.", record
