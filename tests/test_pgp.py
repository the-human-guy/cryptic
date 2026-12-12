import os

import pytest
from playwright.sync_api import expect

from tests.constants import DataTestId, EncryptionAlgo


def test_pgp_is_default_algorithm(cryptic_page):
    cryptic_page.upload_file("a.txt", b"a")
    expect(cryptic_page.by_test_id(DataTestId.CRYPTO_ALGO_DROPDOWN.value)).to_have_value(EncryptionAlgo.PGP.value)
    expect(cryptic_page.by_test_id(DataTestId.PGP_GENERATE_KEYS_BTN.value)).to_be_visible()


@pytest.mark.parametrize("passphrase", ["", "pgp pass ✨"], ids=["unprotected key", "passphrase-protected key"])
@pytest.mark.parametrize("content", [b"Hello PGP", os.urandom(3000), b""], ids=["text", "binary", "empty"])
def test_pgp_generate_keys_encrypt_decrypt_roundtrip(cryptic_page, passphrase, content):
    cryptic_page.upload_file("secret.bin", content, "application/octet-stream")
    cryptic_page.pgp_generate_keys(passphrase)
    private_key, public_key = cryptic_page.pgp_keys()
    if passphrase:
        assert "BEGIN PGP PRIVATE KEY BLOCK" in private_key
    revocation = cryptic_page.by_test_id(DataTestId.PGP_REVOCATION_CERT_FIELD.value).input_value()
    assert "BEGIN PGP PUBLIC KEY BLOCK" in revocation

    cryptic_page.pgp_encrypt_selected()
    _, encrypted = cryptic_page.download_file("enc-secret.bin")
    # a binary OpenPGP message (first byte is a packet header)
    assert encrypted[0] & 0x80
    assert len(encrypted) > len(content)
    assert cryptic_page.file_info()["size"] == len(encrypted)

    cryptic_page.pgp_decrypt_selected()
    _, decrypted = cryptic_page.download_file("dec-enc-secret.bin")
    assert decrypted == content


def test_pgp_decrypt_with_wrong_passphrase_fails(cryptic_page):
    cryptic_page.upload_file("a.txt", b"secret")
    cryptic_page.pgp_generate_keys("right")
    cryptic_page.pgp_encrypt_selected()
    cryptic_page.pgp_enter_passphrase("wrong")
    cryptic_page.click_decrypt_button()
    assert cryptic_page.wait_for_dialog().startswith("Decryption failed")
    cryptic_page.expect_file_names(["a.txt", "enc-a.txt"])


def test_pgp_unprotected_key_ignores_passphrase(cryptic_page):
    cryptic_page.upload_file("a.txt", b"secret")
    cryptic_page.pgp_generate_keys("")
    cryptic_page.pgp_encrypt_selected()
    cryptic_page.pgp_enter_passphrase("something typed by mistake")
    cryptic_page.pgp_decrypt_selected()
    _, decrypted = cryptic_page.download_file("dec-enc-a.txt")
    assert decrypted == b"secret"


def test_pgp_encrypt_without_public_key_fails(cryptic_page):
    cryptic_page.upload_file("a.txt", b"secret")
    cryptic_page.click_encrypt_button()
    assert cryptic_page.wait_for_dialog().startswith("Encryption failed")
    cryptic_page.expect_file_names(["a.txt"])


def test_pgp_decrypt_without_private_key_fails(cryptic_page):
    cryptic_page.upload_file("a.txt", b"not a pgp message")
    cryptic_page.click_decrypt_button()
    assert cryptic_page.wait_for_dialog().startswith("Decryption failed")
    cryptic_page.expect_file_names(["a.txt"])


def test_pgp_decrypt_with_other_key_fails(cryptic_page):
    cryptic_page.upload_file("a.txt", b"secret")
    cryptic_page.pgp_generate_keys("")
    cryptic_page.pgp_encrypt_selected()
    cryptic_page.pgp_generate_keys("")  # new key pair
    cryptic_page.click_decrypt_button()
    assert cryptic_page.wait_for_dialog().startswith("Decryption failed")


def test_pgp_download_and_upload_keys(cryptic_page):
    cryptic_page.upload_file("a.txt", b"secret")
    cryptic_page.pgp_generate_keys("pass")
    private_key, public_key = cryptic_page.pgp_keys()
    cryptic_page.pgp_encrypt_selected()

    name, keys_file = cryptic_page.expect_download(
        lambda: cryptic_page.click_element(DataTestId.PGP_DOWNLOAD_KEYS_BTN.value)
    )
    assert name == "keys.txt"
    assert keys_file.decode() == private_key + "\n\n" + public_key

    # clear both keys with the delete buttons
    cryptic_page.pgp_cover("privkey").get_by_test_id(DataTestId.ISC_DELETE.value).click()
    cryptic_page.pgp_cover("pubkey").get_by_test_id(DataTestId.ISC_DELETE.value).click()
    expect(cryptic_page.pgp_private_key()).to_have_value("")
    expect(cryptic_page.pgp_public_key()).to_have_value("")
    expect(cryptic_page.by_test_id(DataTestId.PGP_DOWNLOAD_KEYS_BTN.value)).to_have_count(0)

    # "Upload keys" reads both keys from one file
    with cryptic_page.page.expect_file_chooser() as fc_info:
        cryptic_page.click_element(DataTestId.PGP_UPLOAD_KEYS_BTN.value)
    fc_info.value.set_files([{"name": "keys.txt", "mimeType": "text/plain", "buffer": keys_file}])
    expect(cryptic_page.pgp_private_key()).to_have_value(private_key.strip())
    expect(cryptic_page.pgp_public_key()).to_have_value(public_key.strip())

    cryptic_page.pgp_decrypt_selected()
    _, decrypted = cryptic_page.download_file("dec-enc-a.txt")
    assert decrypted == b"secret"


def test_pgp_key_fields_upload_download_copy(cryptic_page):
    cryptic_page.upload_file("a.txt", b"secret")
    cryptic_page.pgp_generate_keys("")
    private_key, public_key = cryptic_page.pgp_keys()

    for cover_name, field_name, value in [("privkey", "privateKey", private_key), ("pubkey", "publicKey", public_key)]:
        cover = cryptic_page.pgp_cover(cover_name)
        # copy
        cover.get_by_test_id(DataTestId.ISC_COPY.value).click()
        cryptic_page.page.wait_for_function("v => navigator.clipboard.readText().then(t => t === v)", arg=value)
        # download
        name, data = cryptic_page.expect_download(lambda: cover.get_by_test_id(DataTestId.ISC_DOWNLOAD.value).click())
        assert name in (field_name, field_name + ".txt")
        assert data.decode() == value
        # delete + upload from file
        cover.get_by_test_id(DataTestId.ISC_DELETE.value).click()
        with cryptic_page.page.expect_file_chooser() as fc_info:
            cover.get_by_test_id(DataTestId.ISC_UPLOAD.value).click()
        fc_info.value.set_files([{"name": "key.asc", "mimeType": "text/plain", "buffer": data}])
        expect(cover.locator("textarea")).to_have_value(value)

    # the keys can also be pasted / typed
    cryptic_page.pgp_public_key().fill(public_key)
    cryptic_page.pgp_encrypt_selected()
    cryptic_page.pgp_decrypt_selected()
    _, decrypted = cryptic_page.download_file("dec-enc-a.txt")
    assert decrypted == b"secret"


def test_pgp_revocation_certificate_copy_and_download(cryptic_page):
    cryptic_page.upload_file("a.txt", b"a")
    cryptic_page.pgp_generate_keys("")
    cert = cryptic_page.by_test_id(DataTestId.PGP_REVOCATION_CERT_FIELD.value).input_value()
    cover = cryptic_page.pgp_cover("revoc-cert")
    cover.get_by_test_id(DataTestId.ISC_COPY.value).click()
    cryptic_page.page.wait_for_function("v => navigator.clipboard.readText().then(t => t === v)", arg=cert)
    name, data = cryptic_page.expect_download(lambda: cover.get_by_test_id(DataTestId.ISC_DOWNLOAD.value).click())
    assert name in ("revocCert", "revocCert.txt")
    assert data.decode() == cert


def test_pgp_keys_are_kept_when_switching_files(cryptic_page):
    cryptic_page.upload_file("a.txt", b"content a")
    cryptic_page.upload_file("b.txt", b"content b")
    cryptic_page.pgp_generate_keys("")
    keys = cryptic_page.pgp_keys()
    cryptic_page.select_file("a.txt")
    assert cryptic_page.pgp_keys() == keys
    cryptic_page.pgp_encrypt_selected()
    cryptic_page.pgp_decrypt_selected()
    _, decrypted = cryptic_page.download_file("dec-enc-a.txt")
    assert decrypted == b"content a"
