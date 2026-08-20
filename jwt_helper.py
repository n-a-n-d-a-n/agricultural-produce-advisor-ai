"""
jwt_helper.py — KrishiAdvisor AI
Robust JSON Web Token (JWT) encoding, decoding, and extraction utilities.
Supports PyJWT if installed, with a built-in RFC 7519 HS256 fallback (using standard hmac + hashlib)
so JWT authentication will NEVER crash due to missing dependencies.
"""

import os
import time
import json
import base64
import hmac
import hashlib
from typing import Optional, Dict, Any

try:
    import jwt as pyjwt
    HAS_PYJWT = True
except ImportError:
    HAS_PYJWT = False

DEFAULT_SECRET_KEY = os.environ.get('JWT_SECRET_KEY', 'krishi-v2-secret-2024-maharashtra')


def _base64url_encode(data: bytes) -> str:
    """Encode bytes to base64url string without padding."""
    return base64.urlsafe_b64encode(data).rstrip(b'=').decode('utf-8')


def _base64url_decode(data_str: str) -> bytes:
    """Decode base64url string with proper padding."""
    padding = '=' * ((4 - len(data_str) % 4) % 4)
    return base64.urlsafe_b64decode((data_str + padding).encode('utf-8'))


def generate_jwt(payload: Dict[str, Any], secret_key: str = DEFAULT_SECRET_KEY, expires_in_seconds: int = 86400) -> str:
    """
    Generate a signed HS256 JWT token.
    :param payload: Dict containing token data (e.g. {"user_id": 1, "name": "Farmer"})
    :param secret_key: Secret key used to sign the token
    :param expires_in_seconds: Token validity duration (default: 24 hours)
    :return: Signed JWT token string
    """
    payload_copy = dict(payload)
    now = int(time.time())
    if 'iat' not in payload_copy:
        payload_copy['iat'] = now
    if 'exp' not in payload_copy:
        payload_copy['exp'] = now + expires_in_seconds

    if HAS_PYJWT:
        token = pyjwt.encode(payload_copy, secret_key, algorithm='HS256')
        return token if isinstance(token, str) else token.decode('utf-8')

    # Pure Python RFC 7519 fallback
    header = {"alg": "HS256", "typ": "JWT"}
    header_b64 = _base64url_encode(json.dumps(header, separators=(',', ':')).encode('utf-8'))
    payload_b64 = _base64url_encode(json.dumps(payload_copy, separators=(',', ':')).encode('utf-8'))
    
    signing_input = f"{header_b64}.{payload_b64}".encode('utf-8')
    signature = hmac.new(secret_key.encode('utf-8'), signing_input, hashlib.sha256).digest()
    sig_b64 = _base64url_encode(signature)

    return f"{header_b64}.{payload_b64}.{sig_b64}"


def decode_jwt(token: str, secret_key: str = DEFAULT_SECRET_KEY) -> Dict[str, Any]:
    """
    Decode and verify a signed HS256 JWT token.
    :param token: JWT token string (with or without 'Bearer ' prefix)
    :param secret_key: Secret key used for verification
    :return: Decoded payload dictionary
    :raises ValueError: If token is expired, tampered, or invalid
    """
    if not token or not isinstance(token, str):
        raise ValueError("JWT token must be a non-empty string")

    # Strip whitespace and 'Bearer ' prefix
    token = token.strip()
    if token.lower().startswith('bearer '):
        token = token[7:].strip()

    if not token:
        raise ValueError("Empty JWT token")

    if HAS_PYJWT:
        try:
            return pyjwt.decode(token, secret_key, algorithms=['HS256'])
        except pyjwt.ExpiredSignatureError:
            raise ValueError("JWT token has expired")
        except pyjwt.InvalidTokenError as e:
            raise ValueError(f"Invalid JWT token: {str(e)}")

    # Pure Python RFC 7519 fallback verification
    parts = token.split('.')
    if len(parts) != 3:
        raise ValueError("Invalid JWT token format (expected 3 parts)")

    header_b64, payload_b64, sig_b64 = parts

    try:
        header = json.loads(_base64url_decode(header_b64).decode('utf-8'))
        if header.get('alg') != 'HS256':
            raise ValueError(f"Unsupported JWT algorithm: {header.get('alg')}")
    except Exception as e:
        raise ValueError(f"Invalid JWT header: {str(e)}")

    # Verify Signature
    signing_input = f"{header_b64}.{payload_b64}".encode('utf-8')
    expected_sig = hmac.new(secret_key.encode('utf-8'), signing_input, hashlib.sha256).digest()
    
    try:
        actual_sig = _base64url_decode(sig_b64)
    except Exception:
        raise ValueError("Invalid JWT signature encoding")

    if not hmac.compare_digest(expected_sig, actual_sig):
        raise ValueError("JWT signature verification failed (invalid secret or tampered token)")

    # Decode Payload
    try:
        payload = json.loads(_base64url_decode(payload_b64).decode('utf-8'))
    except Exception as e:
        raise ValueError(f"Invalid JWT payload: {str(e)}")

    # Expiration Check
    exp = payload.get('exp')
    if exp is not None:
        try:
            exp_time = int(exp)
            if int(time.time()) > exp_time:
                raise ValueError("JWT token has expired")
        except (ValueError, TypeError):
            pass

    return payload


def extract_jwt_from_request(request) -> Optional[str]:
    """
    Extract JWT token from a Flask request object.
    Checks:
    1. Authorization header: "Bearer <token>"
    2. X-Access-Token header: "<token>"
    3. Query parameter: "?token=<token>"
    4. JSON body field: {"token": "<token>"}
    :param request: Flask request object
    :return: Token string or None
    """
    if not request:
        return None

    # 1. Authorization header
    auth_header = request.headers.get('Authorization') or request.headers.get('authorization')
    if auth_header:
        parts = auth_header.split()
        if len(parts) == 2 and parts[0].lower() == 'bearer':
            return parts[1]
        elif len(parts) == 1:
            return parts[0]

    # 2. X-Access-Token header
    x_token = request.headers.get('X-Access-Token') or request.headers.get('x-access-token')
    if x_token:
        return x_token.strip()

    # 3. Query parameter
    query_token = request.args.get('token') or request.args.get('jwt')
    if query_token:
        return query_token.strip()

    # 4. JSON body
    if request.is_json:
        try:
            body = request.get_json(silent=True) or {}
            json_token = body.get('token') or body.get('jwt_token') or body.get('access_token')
            if json_token and isinstance(json_token, str):
                return json_token.strip()
        except Exception:
            pass

    return None
