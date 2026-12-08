from dataclasses import dataclass
from enum import Enum


class DataTestId(Enum):
    # file list / page
    UPLOAD_FILE_BTN = "upload-file-btn"
    DROPZONE_FILE_INPUT = "dropzone-file-input"
    CREATE_NEW_FILE_BTN = "create-new-file-btn"
    RESET_BTN = "reset-form-btn"
    FILE_LIST = "file-list"
    # file info
    FILE_INFO_FILENAME = "file-info-filename"
    FILE_INFO_MODIFIED_DATE = "file-info-modified-date"
    FILE_INFO_SIZE = "file-info-size"
    FILE_INFO_TYPE = "file-info-type"
    FILE_INFO_EDIT_BTN = "file-info-btn-edit"
    # editor
    TEXT_TO_ENCRYPT_TEXTAREA = "file-editor-mode-text-input"
    SAVE_FILE_BTN = "file-editor-btn-save"
    EDITOR_PRE_BTN = "file-editor-btn-pre"
    EDITOR_RESET_BTN = "file-editor-btn-reset"
    EDITOR_EDIT_MODE_DROPDOWN = "file-editor-edit-mode-selector"
    EDITOR_PREVIEW_MODE_DROPDOWN = "file-editor-preview-mode-selector"
    EDITOR_HTML_PREVIEW = "file-editor-mode-html-preview"
    EDITOR_IMG_PREVIEW = "file-editor-mode-img-preview"
    # cryptography
    CRYPTO_ALGO_DROPDOWN = "crypto-algo-selector"
    ENCRYPT_BTN = "crypto-btn-encrypt"
    DECRYPT_BTN = "crypto-btn-decrypt"
    # AES
    AES_KEY_EXTRACTABILITY_DROPDOWN = "aes-key-extractability-selector"
    PASSWORD_FIELD = "aes-passphrase-input"
    SUMMARY_BTN = "//summary[text()='Details']"
    # PGP
    PGP_UPLOAD_KEYS_BTN = "pgp-btn-upload-keys"
    PGP_PASSPHRASE_FIELD = "pgp-input-passphrase"
    PGP_GENERATE_KEYS_BTN = "pgp-gen-keys-btn"
    PGP_PRIVATE_KEY_TEXTAREA = "pgp-input-privkey"
    PGP_PUBLIC_KEY_TEXTAREA = "pgp-input-pubkey"
    PGP_DOWNLOAD_KEYS_BTN = "pgp-btn-download-keys"
    PGP_REVOCATION_CERT_FIELD = "pgp-revoc-cert-input"
    # input smart cover buttons
    ISC_DELETE = "isc-delete"
    ISC_UPLOAD = "isc-upload"
    ISC_DOWNLOAD = "isc-download"
    ISC_COPY = "isc-copy"


class EncryptionAlgo(Enum):
    GCM = "GCM"
    CBC = "CBC"
    PGP = "PGP"


class ElementId(Enum):
    AUTH_TAG_FIELD = "#cryptoInfo_authTag_base64"
    AES_KEY_EXTRACTED_FIELD = "#cryptoInfo_aesKeyExtracted_base64"
    IV_FIELD = "#cryptoInfo_iv_base64"
    SALT_FIELD = "#cryptoInfo_salt_base64"
    CYPHERED_TEXT_FIELD_GSM = "#cryptoInfo_cipherTextWithoutAuthTag_base64"
    CYPHERED_TEXT_FIELD_CBC = "#cryptoInfo_cipherText_base64"


# must match js/utils/aes-file-format.js
MAGIC = b"CRYPTIC"
FORMAT_VERSION = 1
HEADER_BYTE_SIZE = len(MAGIC) + 1 + 1 + 4
ALGORITHM_ID = {EncryptionAlgo.GCM.value: 1, EncryptionAlgo.CBC.value: 2}
SALT_BYTE_SIZE = 16
IV_BYTE_SIZE = {EncryptionAlgo.GCM.value: 12, EncryptionAlgo.CBC.value: 16}
PBKDF2_ITERATIONS = 600000
LEGACY_PBKDF2_ITERATIONS = 250000
FILE_MAX_SIZE = 1024 * 1024 * 50

NON_EXTRACTABLE_KEY = "non-extractable key"


@dataclass
class EncryptionInfo:
    iv: str
    aes_key: str
    encrypted_text: str = None
    auth_tag: str = None
