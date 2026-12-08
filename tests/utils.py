import hashlib
import os
import struct
from base64 import b64decode, b64encode
from dataclasses import dataclass
from pathlib import Path

from Cryptodome.Cipher import AES
from Cryptodome.Util.Padding import pad, unpad

from tests.constants import (
    ALGORITHM_ID,
    FORMAT_VERSION,
    HEADER_BYTE_SIZE,
    IV_BYTE_SIZE,
    LEGACY_PBKDF2_ITERATIONS,
    MAGIC,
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


def derive_key(password: str, salt: bytes, iterations: int = PBKDF2_ITERATIONS) -> bytes:
    """PBKDF2-HMAC-SHA256 key derivation, as in js/utils/aes-*.js."""
    return hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations, dklen=32)


def build_header(algo: str, iterations: int = PBKDF2_ITERATIONS, version: int = FORMAT_VERSION) -> bytes:
    return MAGIC + struct.pack(">BBI", version, ALGORITHM_ID[algo], iterations)


def parse_file(data: bytes, algo: str) -> dict:
    """Split a file encrypted by the app into its parts (see js/utils/aes-file-format.js)."""
    header, iterations, offset = b"", LEGACY_PBKDF2_ITERATIONS, 0
    if data.startswith(MAGIC):
        version, algo_id, iterations = struct.unpack(">BBI", data[len(MAGIC) : HEADER_BYTE_SIZE])
        assert version == FORMAT_VERSION and algo_id == ALGORITHM_ID[algo]
        header, offset = data[:HEADER_BYTE_SIZE], HEADER_BYTE_SIZE
    iv_size = IV_BYTE_SIZE[algo]
    salt = data[offset : offset + SALT_BYTE_SIZE]
    iv = data[offset + SALT_BYTE_SIZE : offset + SALT_BYTE_SIZE + iv_size]
    cipher_text = data[offset + SALT_BYTE_SIZE + iv_size :]
    return {"header": header, "iterations": iterations, "salt": salt, "iv": iv, "cipher_text": cipher_text}


def decrypt_file(data: bytes, password: str, algo: str) -> bytes:
    """Decrypt a file encrypted by the app, with standard PBKDF2 + AES (pycryptodome)."""
    parts = parse_file(data, algo)
    key = derive_key(password, parts["salt"], parts["iterations"])
    cipher_text = parts["cipher_text"]
    if algo == EncryptionAlgo.GCM.value:
        cipher = AES.new(key=key, mode=AES.MODE_GCM, nonce=parts["iv"])
        cipher.update(parts["header"])  # the header is authenticated as additional data
        return cipher.decrypt_and_verify(cipher_text[:-16], cipher_text[-16:])
    cipher = AES.new(key=key, mode=AES.MODE_CBC, iv=parts["iv"])
    return unpad(cipher.decrypt(cipher_text), AES.block_size)


def encrypt_file(
    data: bytes, password: str, algo: str, iterations: int = PBKDF2_ITERATIONS, legacy: bool = False
) -> bytes:
    """Encrypt a file in the format the app decrypts (legacy=True: old format without header)."""
    if legacy:
        iterations = LEGACY_PBKDF2_ITERATIONS
    header = b"" if legacy else build_header(algo, iterations)
    salt = os.urandom(SALT_BYTE_SIZE)
    iv = os.urandom(IV_BYTE_SIZE[algo])
    key = derive_key(password, salt, iterations)
    if algo == EncryptionAlgo.GCM.value:
        cipher = AES.new(key=key, mode=AES.MODE_GCM, nonce=iv)
        cipher.update(header)
        cipher_text, tag = cipher.encrypt_and_digest(data)
        return header + salt + iv + cipher_text + tag
    cipher = AES.new(key=key, mode=AES.MODE_CBC, iv=iv)
    return header + salt + iv + cipher.encrypt(pad(data, AES.block_size))


def find_project_root(start_path=None):
    start_path = start_path or Path(__file__).resolve()
    current_path = start_path
    while current_path != Path(current_path.root):
        if (current_path / ".gitignore").exists():
            return current_path
        current_path = current_path.parent
    raise FileNotFoundError("Project root not found")
