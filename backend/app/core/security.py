import base64
import hashlib
import hmac
import json
import secrets
import time
from typing import Any, Dict, Optional

from backend.app.core.config import settings


def _b64url_encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _b64url_decode(data: str) -> bytes:
    padding = "=" * (-len(data) % 4)
    return base64.urlsafe_b64decode(data + padding)


def hash_password(password: str) -> str:
    """Hash a plaintext password with PBKDF2-HMAC-SHA256 and a random 16-byte salt."""
    salt = secrets.token_bytes(16)
    iterations = 200_000
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations)
    return f"pbkdf2_sha256${iterations}${_b64url_encode(salt)}${_b64url_encode(digest)}"


def verify_password(password: str, stored_hash: Optional[str]) -> bool:
    """Verify a password against a PBKDF2-HMAC-SHA256 hash using constant-time compare."""
    if not stored_hash or "$" not in stored_hash:
        return False
    parts = stored_hash.split("$")
    if len(parts) != 4 or parts[0] != "pbkdf2_sha256":
        return False
    try:
        iterations = int(parts[1])
        salt = _b64url_decode(parts[2])
        expected = _b64url_decode(parts[3])
    except Exception:
        return False
    candidate = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations)
    return hmac.compare_digest(candidate, expected)


def create_access_token(
    user_id: str,
    email: str,
    role: str = "user",
    expires_hours: Optional[int] = None,
) -> str:
    """Create a signed HS256 JWT token without external dependencies."""
    ttl_hours = expires_hours or settings.ACCESS_TOKEN_EXPIRE_HOURS
    now = int(time.time())
    header = {"alg": "HS256", "typ": "JWT"}
    payload = {
        "sub": user_id,
        "email": email,
        "role": role,
        "iat": now,
        "exp": now + ttl_hours * 3600,
    }
    header_b64 = _b64url_encode(json.dumps(header, separators=(",", ":")).encode("utf-8"))
    payload_b64 = _b64url_encode(json.dumps(payload, separators=(",", ":")).encode("utf-8"))
    signing_input = f"{header_b64}.{payload_b64}".encode("ascii")
    sig = hmac.new(settings.SECRET_KEY.encode("utf-8"), signing_input, hashlib.sha256).digest()
    return f"{header_b64}.{payload_b64}.{_b64url_encode(sig)}"


def decode_access_token(token: str) -> Optional[Dict[str, Any]]:
    """Validate HS256 signature & expiry, returning payload claims or None."""
    if not token or token.count(".") != 2:
        return None
    try:
        header_b64, payload_b64, sig_b64 = token.split(".")
        signing_input = f"{header_b64}.{payload_b64}".encode("ascii")
        expected_sig = hmac.new(settings.SECRET_KEY.encode("utf-8"), signing_input, hashlib.sha256).digest()
        provided_sig = _b64url_decode(sig_b64)
        if not hmac.compare_digest(expected_sig, provided_sig):
            return None
        payload = json.loads(_b64url_decode(payload_b64).decode("utf-8"))
        if int(payload.get("exp", 0)) < int(time.time()):
            return None
        return payload
    except Exception:
        return None


def generate_extension_token() -> str:
    """Generate a scoped Chrome Companion Extension bearer token."""
    return f"hf_ext_{secrets.token_urlsafe(32)}"


def _keystream(nonce: bytes, length: int) -> bytes:
    """Derive a deterministic SHA-256 counter keystream from SECRET_KEY and nonce."""
    secret = settings.SECRET_KEY.encode("utf-8")
    out = bytearray()
    counter = 0
    while len(out) < length:
        block = hashlib.sha256(secret + nonce + counter.to_bytes(4, "big")).digest()
        out.extend(block)
        counter += 1
    return bytes(out[:length])


def encrypt_secret(data: Dict[str, Any]) -> str:
    """Encrypt & HMAC-authenticate sensitive credential dicts with SECRET_KEY."""
    plaintext = json.dumps(data, separators=(",", ":")).encode("utf-8")
    nonce = secrets.token_bytes(16)
    stream = _keystream(nonce, len(plaintext))
    ciphertext = bytes(a ^ b for a, b in zip(plaintext, stream))
    tag = hmac.new(settings.SECRET_KEY.encode("utf-8"), nonce + ciphertext, hashlib.sha256).digest()
    return f"v1.{_b64url_encode(nonce)}.{_b64url_encode(ciphertext)}.{_b64url_encode(tag)}"


def decrypt_secret(blob: Optional[str]) -> Dict[str, Any]:
    """Verify HMAC tag and decrypt stored credential payload."""
    if not blob or not blob.startswith("v1."):
        return {}
    try:
        _, nonce_b64, ct_b64, tag_b64 = blob.split(".")
        nonce = _b64url_decode(nonce_b64)
        ciphertext = _b64url_decode(ct_b64)
        tag = _b64url_decode(tag_b64)
        expected = hmac.new(settings.SECRET_KEY.encode("utf-8"), nonce + ciphertext, hashlib.sha256).digest()
        if not hmac.compare_digest(tag, expected):
            return {}
        stream = _keystream(nonce, len(ciphertext))
        plaintext = bytes(a ^ b for a, b in zip(ciphertext, stream))
        return json.loads(plaintext.decode("utf-8"))
    except Exception:
        return {}
