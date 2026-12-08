import hashlib
import os
from base64 import b64decode, b64encode
from dataclasses import dataclass
from pathlib import Path

from Cryptodome.Cipher import AES
from Cryptodome.Util.Padding import pad, unpad

from tests.constants import (
    IV_BYTE_SIZE,
    PBKDF2_ITERATIONS,
    SALT_BYTE_SIZE,
    EncryptionAlgo,
)


@dataclass
class EncryptionResult:
    encrypted_text: str


def encrypt(plain_text: str, key: str, iv: str, algo: str):
    """Encrypt like the app does, given the (extracted) AES key and IV shown in the app."""
    key_bytes = b64decode(key)
    iv_bytes = b64decode(iv)
    if algo == EncryptionAlgo.GCM.value:
        cipher_config = AES.new(key=key_bytes, mode=AES.MODE_GCM, nonce=iv_bytes)
        cipher_text, tag = cipher_config.encrypt_and_digest(bytes(plain_text, "utf-8"))
    else:
        plain_text_pad_aes = pad(plain_text.encode(), AES.block_size)
        cipher_config = AES.new(key=key_bytes, mode=AES.MODE_CBC, iv=iv_bytes)
        cipher_text = cipher_config.encrypt(plain_text_pad_aes)
    encryption_result = EncryptionResult(encrypted_text=b64encode(cipher_text).decode("utf-8"))
    return encryption_result


def derive_key(password: str, salt: bytes) -> bytes:
    """PBKDF2-HMAC-SHA256 key derivation, as in js/utils/aes-*.js."""
    return hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, PBKDF2_ITERATIONS, dklen=32)


def decrypt_file(data: bytes, password: str, algo: str) -> bytes:
    """Decrypt a file encrypted by the app: salt + iv + ciphertext (+ 16 byte auth tag for GCM)."""
    iv_size = IV_BYTE_SIZE[algo]
    salt, iv, cipher_text = (
        data[:SALT_BYTE_SIZE],
        data[SALT_BYTE_SIZE : SALT_BYTE_SIZE + iv_size],
        data[SALT_BYTE_SIZE + iv_size :],
    )
    key = derive_key(password, salt)
    if algo == EncryptionAlgo.GCM.value:
        cipher = AES.new(key=key, mode=AES.MODE_GCM, nonce=iv)
        return cipher.decrypt_and_verify(cipher_text[:-16], cipher_text[-16:])
    cipher = AES.new(key=key, mode=AES.MODE_CBC, iv=iv)
    return unpad(cipher.decrypt(cipher_text), AES.block_size)


def encrypt_file(data: bytes, password: str, algo: str) -> bytes:
    """Encrypt a file in the format the app can decrypt."""
    salt = os.urandom(SALT_BYTE_SIZE)
    iv = os.urandom(IV_BYTE_SIZE[algo])
    key = derive_key(password, salt)
    if algo == EncryptionAlgo.GCM.value:
        cipher = AES.new(key=key, mode=AES.MODE_GCM, nonce=iv)
        cipher_text, tag = cipher.encrypt_and_digest(data)
        return salt + iv + cipher_text + tag
    cipher = AES.new(key=key, mode=AES.MODE_CBC, iv=iv)
    return salt + iv + cipher.encrypt(pad(data, AES.block_size))


def find_project_root(start_path=None):
    start_path = start_path or Path(__file__).resolve()
    current_path = start_path
    while current_path != Path(current_path.root):
        if (current_path / ".gitignore").exists():
            return current_path
        current_path = current_path.parent
    raise FileNotFoundError("Project root not found")
