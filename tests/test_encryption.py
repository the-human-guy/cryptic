import os
import shutil
import struct
import subprocess
from base64 import b64decode

import pytest
from Cryptodome.Cipher import AES
from playwright.sync_api import expect

from tests.constants import (
    ALGORITHM_ID,
    FORMAT_VERSION,
    HEADER_BYTE_SIZE,
    IV_BYTE_SIZE,
    MAGIC,
    NON_EXTRACTABLE_KEY,
    PBKDF2_ITERATIONS,
    SALT_BYTE_SIZE,
    DataTestId,
    EncryptionAlgo,
)
from tests.utils import decrypt_file, derive_key, encrypt, encrypt_file, parse_file

AES_ALGOS = [EncryptionAlgo.GCM.value, EncryptionAlgo.CBC.value]


@pytest.mark.parametrize(
    "text, password, encryption_algo",
    [
        ("Hello world", "1a2b3c4d5e6f7g8h", EncryptionAlgo.GCM.value),
        ("My precious", "Wa1t4!t_ dUmbA$$", EncryptionAlgo.GCM.value),
    ],
    ids=[
        "Weak pass without special symbols",
        "Strong pass with special symbols",
    ],
)
def test_can_encrypt_file_with_aes_gcm(cryptic_page, text, password, encryption_algo):
    cryptic_page.click_create_new_button()
    cryptic_page.enter_text_to_encrypt(text)
    cryptic_page.click_save_file_button()
    cryptic_page.select_crypto_algorithm(encryption_algo)
    cryptic_page.enter_password(password)
    cryptic_page.select_aes_key_extractability()
    cryptic_page.click_encrypt_button()
    cryptic_page.click_details()
    actual_data = cryptic_page.get_encryption_details(algo=encryption_algo)
    expected_data = encrypt(
        plain_text=text,
        key=actual_data.aes_key,
        iv=actual_data.iv,
        algo=encryption_algo,
    )
    assert actual_data.encrypted_text == expected_data.encrypted_text
    cryptic_page.click_reset_button()


@pytest.mark.parametrize(
    "text, password, encryption_algo",
    [
        ("Hello world", "1a2b3c4d5e6f7g8h", EncryptionAlgo.CBC.value),
        ("My precious", "Wa1t4!t_ dUmbA$$", EncryptionAlgo.CBC.value),
    ],
    ids=[
        "Weak pass without special symbols",
        "Strong pass with special symbols",
    ],
)
def test_can_encrypt_file_with_aes_cbc(cryptic_page, text, password, encryption_algo):
    cryptic_page.click_create_new_button()
    cryptic_page.enter_text_to_encrypt(text)
    cryptic_page.click_save_file_button()
    cryptic_page.select_crypto_algorithm(encryption_algo)
    cryptic_page.enter_password(password)
    cryptic_page.select_aes_key_extractability()
    cryptic_page.click_encrypt_button()
    cryptic_page.click_details()
    actual_data = cryptic_page.get_encryption_details(algo=encryption_algo)
    expected_data = encrypt(
        plain_text=text,
        key=actual_data.aes_key,
        iv=actual_data.iv,
        algo=encryption_algo,
    )
    assert actual_data.encrypted_text == expected_data.encrypted_text
    cryptic_page.click_reset_button()


@pytest.mark.parametrize("algo", AES_ALGOS)
def test_aes_encrypted_file_format(cryptic_page, algo):
    plain = b"Hello world"
    cryptic_page.upload_file("hello.txt", plain)
    cryptic_page.aes_encrypt_selected(algo, "pass", extractable=True)
    cryptic_page.expect_file_names(["hello.txt", "enc-hello.txt"])
    info = cryptic_page.file_info()
    assert info["type"] == "text/plain"

    _, encrypted = cryptic_page.download_file("enc-hello.txt")
    assert info["size"] == len(encrypted)
    cryptic_page.click_details()
    details = cryptic_page.crypto_details()
    salt, iv = b64decode(details["salt_base64"]), b64decode(details["iv_base64"])
    assert len(salt) == SALT_BYTE_SIZE
    assert len(iv) == IV_BYTE_SIZE[algo]
    # file = header + salt + iv + ciphertext
    header = encrypted[:HEADER_BYTE_SIZE]
    assert header == MAGIC + struct.pack(">BBI", FORMAT_VERSION, ALGORITHM_ID[algo], PBKDF2_ITERATIONS)
    assert details["pbkdf2Iterations"] == str(PBKDF2_ITERATIONS)
    body = encrypted[HEADER_BYTE_SIZE:]
    assert body[:SALT_BYTE_SIZE] == salt
    assert body[SALT_BYTE_SIZE : SALT_BYTE_SIZE + len(iv)] == iv
    assert body[SALT_BYTE_SIZE + len(iv) :] == b64decode(details["cipherText_base64"])
    if algo == EncryptionAlgo.GCM.value:
        assert len(b64decode(details["authTag_base64"])) == 16
        assert b64decode(details["cipherTextWithoutAuthTag_base64"]) + b64decode(
            details["authTag_base64"]
        ) == b64decode(details["cipherText_base64"])
    assert len(b64decode(details["aesKeyExtracted_base64"])) == 32


@pytest.mark.parametrize("algo", AES_ALGOS)
@pytest.mark.parametrize(
    "content",
    [b"Hello world", "Unicode ✨ пароль 🔐".encode(), os.urandom(5000), b""],
    ids=["ascii", "unicode", "binary", "empty"],
)
def test_aes_encrypt_decrypt_roundtrip(cryptic_page, algo, content):
    password = "Wa1t4!t_ dUmbA$$"
    cryptic_page.upload_file("secret.bin", content, "application/octet-stream")
    cryptic_page.aes_encrypt_selected(algo, password)
    _, encrypted = cryptic_page.download_file("enc-secret.bin")
    assert content not in encrypted or content == b""

    # the passphrase is kept, the encrypted file is selected: decrypt it right away
    cryptic_page.click_decrypt_button()
    cryptic_page.expect_selected_file("dec-enc-secret.bin")
    cryptic_page.expect_file_names(["secret.bin", "enc-secret.bin", "dec-enc-secret.bin"])
    name, decrypted = cryptic_page.download_file("dec-enc-secret.bin")
    assert name == "dec-enc-secret.bin"
    assert decrypted == content


@pytest.mark.parametrize("algo", AES_ALGOS)
def test_aes_encrypted_file_can_be_decrypted_elsewhere(cryptic_page, algo):
    """Files encrypted by Cryptic can be decrypted with standard tools (PBKDF2 + AES)."""
    content = os.urandom(1000)
    cryptic_page.upload_file("secret.bin", content, "application/octet-stream")
    cryptic_page.aes_encrypt_selected(algo, "correct horse battery staple")
    _, encrypted = cryptic_page.download_file("enc-secret.bin")
    assert decrypt_file(encrypted, "correct horse battery staple", algo) == content


@pytest.mark.parametrize("algo", AES_ALGOS)
def test_aes_decrypts_file_encrypted_elsewhere(cryptic_page, algo):
    content = "made with pycryptodome ✨".encode()
    cryptic_page.upload_file("ext.enc", encrypt_file(content, "s3cret", algo), "application/octet-stream")
    cryptic_page.select_crypto_algorithm(algo)
    cryptic_page.enter_password("s3cret")
    cryptic_page.click_decrypt_button()
    cryptic_page.expect_selected_file("dec-ext.enc")
    _, decrypted = cryptic_page.download_file("dec-ext.enc")
    assert decrypted == content


@pytest.mark.parametrize("algo", AES_ALGOS)
def test_aes_decrypt_with_wrong_password_fails(cryptic_page, algo):
    # (CBC has no authentication: a wrong key is detected by the padding check only, so a fixed file is
    # used to keep the test deterministic. GCM always detects a wrong key.)
    content = b"top secret"
    cryptic_page.upload_file("secret.enc", encrypt_file(content, "right", algo), "application/octet-stream")
    cryptic_page.select_crypto_algorithm(algo)
    cryptic_page.enter_password("wrong")
    cryptic_page.click_decrypt_button()
    if algo == EncryptionAlgo.GCM.value:
        assert cryptic_page.wait_for_dialog().startswith("Decryption failed")
        cryptic_page.expect_file_names(["secret.enc"])
    else:
        cryptic_page.page.wait_for_timeout(1000)
        names = cryptic_page.file_names()
        if names == ["secret.enc"]:
            assert cryptic_page.dialogs and cryptic_page.dialogs[-1].startswith("Decryption failed")
        else:  # a wrong key happened to produce valid padding: output is garbage, never the plaintext
            _, data = cryptic_page.download_file("dec-secret.enc")
            assert data != content


def test_aes_gcm_detects_tampering(cryptic_page):
    encrypted = bytearray(encrypt_file(b"top secret", "pass", EncryptionAlgo.GCM.value))
    encrypted[-20] ^= 1
    cryptic_page.upload_file("tampered.enc", bytes(encrypted), "application/octet-stream")
    cryptic_page.select_crypto_algorithm(EncryptionAlgo.GCM.value)
    cryptic_page.enter_password("pass")
    cryptic_page.click_decrypt_button()
    assert cryptic_page.wait_for_dialog().startswith("Decryption failed")
    cryptic_page.expect_file_names(["tampered.enc"])


@pytest.mark.parametrize("algo", AES_ALGOS)
def test_aes_requires_passphrase(cryptic_page, algo):
    cryptic_page.upload_file("a.txt", b"a")
    cryptic_page.select_crypto_algorithm(algo)
    cryptic_page.click_encrypt_button()
    assert cryptic_page.wait_for_dialog(1) == "Please enter a passphrase"
    cryptic_page.click_decrypt_button()
    assert cryptic_page.wait_for_dialog(2) == "Please enter a passphrase"
    cryptic_page.expect_file_names(["a.txt"])


@pytest.mark.parametrize("algo", AES_ALGOS)
def test_aes_key_is_not_extractable_by_default(cryptic_page, algo):
    cryptic_page.upload_file("a.txt", b"a")
    cryptic_page.select_crypto_algorithm(algo)
    expect(cryptic_page.by_test_id(DataTestId.AES_KEY_EXTRACTABILITY_DROPDOWN.value)).to_have_value("false")
    cryptic_page.enter_password("pass")
    cryptic_page.click_encrypt_button()
    cryptic_page.expect_selected_file("enc-a.txt")
    cryptic_page.click_details()
    assert cryptic_page.get_aes_key() == NON_EXTRACTABLE_KEY


def test_aes_key_extractability_can_be_switched_back(cryptic_page):
    """Regression: selecting "Non-extractable" again used to yield the string "false" (truthy)."""
    cryptic_page.upload_file("a.txt", b"a")
    cryptic_page.select_crypto_algorithm(EncryptionAlgo.GCM.value)
    cryptic_page.enter_password("pass")
    cryptic_page.select_aes_key_extractability("true")
    cryptic_page.click_encrypt_button()
    cryptic_page.expect_selected_file("enc-a.txt")
    cryptic_page.click_details()
    assert len(b64decode(cryptic_page.get_aes_key())) == 32

    cryptic_page.select_file("a.txt")
    cryptic_page.select_aes_key_extractability("false")
    cryptic_page.click_encrypt_button()
    expect(cryptic_page.page.locator(".file-list__filename")).to_have_count(3)
    expect(cryptic_page.page.locator("#cryptoInfo_aesKeyExtracted_base64")).to_have_value(NON_EXTRACTABLE_KEY)


@pytest.mark.parametrize("algo", AES_ALGOS)
def test_aes_encryption_is_randomized(cryptic_page, algo):
    cryptic_page.upload_file("a.txt", b"same content")
    cryptic_page.aes_encrypt_selected(algo, "pass")
    cryptic_page.select_file("a.txt")
    cryptic_page.click_encrypt_button()
    expect(cryptic_page.page.locator(".file-list__filename")).to_have_count(3)
    _, first = cryptic_page.download_file("enc-a.txt", occurrence=0)
    _, second = cryptic_page.download_file("enc-a.txt", occurrence=1)
    assert parse_file(first, algo)["salt"] != parse_file(second, algo)["salt"]
    assert first != second


def test_aes_details_copy_and_download(cryptic_page):
    cryptic_page.upload_file("a.txt", b"a")
    cryptic_page.aes_encrypt_selected(EncryptionAlgo.GCM.value, "pass", extractable=True)
    cryptic_page.click_details()
    iv = cryptic_page.get_iv()
    cover = cryptic_page.by_test_id("cryptoInfo_iv_base64")
    cover.get_by_test_id(DataTestId.ISC_COPY.value).click()
    cryptic_page.page.wait_for_function("v => navigator.clipboard.readText().then(t => t === v)", arg=iv)
    assert cryptic_page.read_clipboard() == iv

    name, data = cryptic_page.expect_download(lambda: cover.get_by_test_id(DataTestId.ISC_DOWNLOAD.value).click())
    assert name in ("iv_base64", "iv_base64.txt")  # browsers may add an extension
    assert data.decode() == iv


def test_switching_files_keeps_passphrase_and_uses_selected_file(cryptic_page):
    cryptic_page.upload_file("a.txt", b"content a")
    cryptic_page.upload_file("b.txt", b"content b")
    cryptic_page.select_crypto_algorithm(EncryptionAlgo.GCM.value)
    cryptic_page.enter_password("pass")
    cryptic_page.select_file("a.txt")
    cryptic_page.click_encrypt_button()
    cryptic_page.expect_selected_file("enc-a.txt")
    _, encrypted = cryptic_page.download_file("enc-a.txt")
    assert decrypt_file(encrypted, "pass", EncryptionAlgo.GCM.value) == b"content a"


def test_decrypting_with_other_aes_mode_fails(cryptic_page):
    cryptic_page.upload_file("a.txt", b"content a")
    cryptic_page.aes_encrypt_selected(EncryptionAlgo.CBC.value, "pass")
    cryptic_page.select_crypto_algorithm(EncryptionAlgo.GCM.value)
    cryptic_page.enter_password("pass")
    cryptic_page.click_decrypt_button()
    assert cryptic_page.wait_for_dialog().startswith("Decryption failed")


def decrypt_in_app(cryptic_page, data: bytes, algo: str, password: str):
    """Upload `data` and decrypt it with `algo`, return the decrypted bytes (None if it failed)."""
    cryptic_page.upload_file("file.enc", data, "application/octet-stream")
    cryptic_page.select_crypto_algorithm(algo)
    cryptic_page.enter_password(password)
    dialogs = len(cryptic_page.dialogs)
    cryptic_page.click_decrypt_button()
    for _ in range(100):
        if "dec-file.enc" in cryptic_page.file_names():
            return cryptic_page.download_file("dec-file.enc")[1]
        if len(cryptic_page.dialogs) > dialogs:
            return None
        cryptic_page.page.wait_for_timeout(100)
    raise AssertionError("decryption neither succeeded nor failed")


@pytest.mark.parametrize("algo", AES_ALGOS)
def test_aes_decrypts_legacy_files_without_header(cryptic_page, algo):
    """Files encrypted before the header was introduced (250000 iterations) still decrypt."""
    content = b"encrypted with an older version of cryptic"
    legacy = encrypt_file(content, "old pass", algo, legacy=True)
    assert not legacy.startswith(MAGIC)
    assert decrypt_in_app(cryptic_page, legacy, algo, "old pass") == content


@pytest.mark.parametrize("algo", AES_ALGOS)
def test_aes_uses_iteration_count_from_header(cryptic_page, algo):
    content = b"custom iteration count"
    data = encrypt_file(content, "pass", algo, iterations=1000)
    assert decrypt_in_app(cryptic_page, data, algo, "pass") == content


def test_aes_gcm_detects_header_tampering(cryptic_page):
    data = bytearray(encrypt_file(b"top secret", "pass", EncryptionAlgo.GCM.value))
    # the iteration count is the only header field the parser accepts any value for
    struct.pack_into(">I", data, len(MAGIC) + 2, PBKDF2_ITERATIONS - 1)
    assert decrypt_in_app(cryptic_page, bytes(data), EncryptionAlgo.GCM.value, "pass") is None
    assert cryptic_page.dialogs[-1] == "Decryption failed: wrong passphrase or corrupted file"


def test_aes_gcm_authenticates_header_as_additional_data(cryptic_page):
    """The header is GCM additional data: decrypting without it (as AAD) must fail."""
    content = b"aad check"
    cryptic_page.upload_file("a.txt", content)
    cryptic_page.aes_encrypt_selected(EncryptionAlgo.GCM.value, "pass")
    _, encrypted = cryptic_page.download_file("enc-a.txt")
    parts = parse_file(encrypted, EncryptionAlgo.GCM.value)
    key = derive_key("pass", parts["salt"], parts["iterations"])
    ct, tag = parts["cipher_text"][:-16], parts["cipher_text"][-16:]
    with pytest.raises(ValueError):
        AES.new(key=key, mode=AES.MODE_GCM, nonce=parts["iv"]).decrypt_and_verify(ct, tag)
    cipher = AES.new(key=key, mode=AES.MODE_GCM, nonce=parts["iv"])
    cipher.update(parts["header"])
    assert cipher.decrypt_and_verify(ct, tag) == content


@pytest.mark.parametrize(
    "encrypted_with, selected",
    [(EncryptionAlgo.GCM.value, EncryptionAlgo.CBC.value), (EncryptionAlgo.CBC.value, EncryptionAlgo.GCM.value)],
)
def test_aes_header_tells_which_algorithm_to_use(cryptic_page, encrypted_with, selected):
    data = encrypt_file(b"x", "pass", encrypted_with)
    assert decrypt_in_app(cryptic_page, data, selected, "pass") is None
    label = {"GCM": "AES-256-GCM", "CBC": "AES-256-CBC"}[encrypted_with]
    assert cryptic_page.dialogs[-1] == f"Decryption failed: This file was encrypted with {label}, select it to decrypt"


@pytest.mark.parametrize(
    "header, message",
    [
        (MAGIC + struct.pack(">BBI", 2, 1, PBKDF2_ITERATIONS), "Unsupported file format version: 2"),
        (MAGIC + struct.pack(">BBI", 1, 9, PBKDF2_ITERATIONS), "Unknown encryption algorithm in file header"),
        (MAGIC + struct.pack(">BBI", 1, 1, 0), "Invalid PBKDF2 iteration count: 0"),
        (MAGIC + struct.pack(">BBI", 1, 1, 4_000_000_000), "Invalid PBKDF2 iteration count: 4000000000"),
    ],
    ids=["version", "algorithm", "zero iterations", "huge iterations"],
)
def test_aes_rejects_invalid_headers(cryptic_page, header, message):
    data = header + os.urandom(SALT_BYTE_SIZE + 12 + 32)
    assert decrypt_in_app(cryptic_page, data, EncryptionAlgo.GCM.value, "pass") is None
    assert cryptic_page.dialogs[-1] == "Decryption failed: " + message


@pytest.mark.skipif(not shutil.which("openssl"), reason="openssl CLI not installed")
def test_aes_cbc_file_can_be_decrypted_with_openssl_cli(cryptic_page, tmp_path):
    """Shows the files are standard: derive the key and decrypt with the openssl command line (OpenSSL 3)."""
    content = "decrypted by openssl ✨\n".encode()
    password = "openssl pass"
    cryptic_page.upload_file("a.txt", content)
    cryptic_page.aes_encrypt_selected(EncryptionAlgo.CBC.value, password)
    _, encrypted = cryptic_page.download_file("enc-a.txt")
    parts = parse_file(encrypted, EncryptionAlgo.CBC.value)

    key = subprocess.run(
        [
            "openssl", "kdf", "-keylen", "32", "-kdfopt", "digest:SHA256",
            "-kdfopt", f"pass:{password}", "-kdfopt", f"hexsalt:{parts['salt'].hex()}",
            "-kdfopt", f"iter:{parts['iterations']}", "PBKDF2",
        ],
        check=True, capture_output=True, text=True,
    ).stdout.strip().replace(":", "")  # fmt: skip
    cipher_file = tmp_path / "cipher.bin"
    cipher_file.write_bytes(parts["cipher_text"])
    decrypted = subprocess.run(
        ["openssl", "enc", "-d", "-aes-256-cbc", "-K", key, "-iv", parts["iv"].hex(), "-in", str(cipher_file)],
        check=True, capture_output=True,
    ).stdout  # fmt: skip
    assert decrypted == content
