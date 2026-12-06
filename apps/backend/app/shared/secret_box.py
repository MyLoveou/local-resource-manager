"""凭证加密：本机密钥 + HMAC-SHA256 计数器流，避免设置库里的 Token 明文落盘。

密钥文件与数据库同目录（`.secrets.key`，权限 0600）。它不是硬件级保护，
但能防止直接复制/备份数据库时泄露凭证；换机后需要重新填写凭证。
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import os
import secrets
from pathlib import Path

_PREFIX = "v1:"
_NONCE = 16
_TAG = 32


def _key_path(db_path: Path) -> Path:
    return Path(db_path).parent / ".secrets.key"


def _load_key(db_path: Path) -> bytes:
    path = _key_path(db_path)
    try:
        raw = path.read_bytes()
    except FileNotFoundError:
        raw = b""
    if len(raw) == 32:
        return raw
    key = secrets.token_bytes(32)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(key)
    try:
        os.chmod(path, 0o600)
    except OSError:
        pass
    return key


def _keystream(key: bytes, nonce: bytes, length: int) -> bytes:
    out = bytearray()
    counter = 0
    while len(out) < length:
        out.extend(hmac.new(key, nonce + counter.to_bytes(8, "big"), hashlib.sha256).digest())
        counter += 1
    return bytes(out[:length])


def seal(value: str, db_path: Path) -> str:
    """加密明文；空字符串原样返回，已加密值不重复加密。"""
    text = str(value or "")
    if not text or text.startswith(_PREFIX):
        return text
    key = _load_key(db_path)
    nonce = secrets.token_bytes(_NONCE)
    body = text.encode("utf-8")
    cipher = bytes(a ^ b for a, b in zip(body, _keystream(key, nonce, len(body))))
    tag = hmac.new(key, nonce + cipher, hashlib.sha256).digest()
    return _PREFIX + base64.urlsafe_b64encode(nonce + cipher + tag).decode("ascii")


def open_sealed(value: str, db_path: Path) -> str:
    """解密；未加密或密钥不匹配时返回空串，视为未配置。"""
    text = str(value or "")
    if not text:
        return ""
    if not text.startswith(_PREFIX):
        return text
    try:
        raw = base64.urlsafe_b64decode(text[len(_PREFIX) :].encode("ascii"))
        nonce, cipher, tag = raw[:_NONCE], raw[_NONCE:-_TAG], raw[-_TAG:]
        key = _load_key(db_path)
        expected = hmac.new(key, nonce + cipher, hashlib.sha256).digest()
        if not hmac.compare_digest(tag, expected):
            return ""
        plain = bytes(a ^ b for a, b in zip(cipher, _keystream(key, nonce, len(cipher))))
        return plain.decode("utf-8")
    except (ValueError, UnicodeDecodeError, OSError):
        return ""


def seal_blob(blob: dict, db_path: Path, fields: tuple[str, ...]) -> dict:
    """按字段加密 dict 中的字符串值。"""
    out = dict(blob)
    for field in fields:
        value = out.get(field)
        if isinstance(value, str):
            out[field] = seal(value, db_path)
    return out


def open_blob(blob: dict, db_path: Path, fields: tuple[str, ...]) -> dict:
    """按字段解密 dict 中的字符串值。"""
    out = dict(blob)
    for field in fields:
        value = out.get(field)
        if isinstance(value, str):
            out[field] = open_sealed(value, db_path)
    return out
