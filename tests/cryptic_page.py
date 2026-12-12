import re
from pathlib import Path

from playwright.sync_api import Locator, Page, expect

from tests.constants import DataTestId, ElementId, EncryptionAlgo, EncryptionInfo


class CrypticPage:
    """Page object for the Cryptic app."""

    def __init__(self, page: Page, url: str):
        self.page = page
        self.url = url
        self.dialogs: list[str] = []
        self.page_errors: list[str] = []
        self.requests: list[str] = []
        page.on("dialog", self._on_dialog)
        page.on("pageerror", lambda err: self.page_errors.append(str(err)))
        page.context.on("request", lambda req: self.requests.append(req.url))

    def _on_dialog(self, dialog):
        self.dialogs.append(dialog.message)
        dialog.dismiss()

    # --- generic helpers -------------------------------------------------------------------------

    def by_test_id(self, data_test_id: str) -> Locator:
        return self.page.get_by_test_id(data_test_id)

    def click_element(self, data_test_id: str, element: str = "*"):
        self.page.click(f"//{element}[@data-testid='{data_test_id}']")
        return self

    def fill_form(self, data_test_id: str, text: str, element: str = "*"):
        locator = f"//{element}[@data-testid='{data_test_id}']"
        self.page.fill(selector=locator, value=text)
        return self

    def select_dropdown_option(self, data_test_id: str, value: str, element: str = "*"):
        locator = f"//{element}[@data-testid='{data_test_id}']"
        return self.page.select_option(locator, value=value)

    def wait_for_dialog(self, count: int = 1) -> str:
        """Wait until `count` alert dialogs were shown, return the last message."""
        for _ in range(150):
            if len(self.dialogs) >= count:
                return self.dialogs[-1]
            self.page.wait_for_timeout(100)
        raise AssertionError(f"expected {count} dialog(s), got {self.dialogs}")

    def expect_download(self, trigger) -> tuple[str, bytes]:
        """Run `trigger()` and return (suggested filename, content) of the download it starts."""
        with self.page.expect_download() as download_info:
            trigger()
        download = download_info.value
        return download.suggested_filename, Path(download.path()).read_bytes()

    def read_clipboard(self) -> str:
        return self.page.evaluate("navigator.clipboard.readText()")

    # --- app lifecycle ---------------------------------------------------------------------------

    def open(self):
        self.page.goto(self.url)
        self.wait_until_loaded()
        return self

    def reload(self):
        self.page.reload()
        self.wait_until_loaded()
        return self

    def wait_until_loaded(self):
        expect(self.page.get_by_text("Github")).to_be_visible(timeout=30000)
        expect(self.by_test_id(DataTestId.CREATE_NEW_FILE_BTN.value)).to_be_visible()

    # --- file list -------------------------------------------------------------------------------

    def click_create_new_button(self):
        self.click_element(DataTestId.CREATE_NEW_FILE_BTN.value)
        return self

    def upload_file(self, name: str, content: bytes, mime_type: str = "text/plain"):
        """Add a file through the (hidden) file input."""
        self.by_test_id(DataTestId.DROPZONE_FILE_INPUT.value).set_input_files(
            files=[{"name": name, "mimeType": mime_type, "buffer": content}]
        )
        return self

    def upload_file_via_chooser(self, name: str, content: bytes, mime_type: str = "text/plain"):
        """Add a file through the "Choose File" button and the browser's file dialog."""
        with self.page.expect_file_chooser() as fc_info:
            self.click_element(DataTestId.UPLOAD_FILE_BTN.value)
        fc_info.value.set_files(files=[{"name": name, "mimeType": mime_type, "buffer": content}])
        return self

    def file_list_item(self, name: str, occurrence: int | None = None) -> Locator:
        """The file list entry with exactly this file name.

        If several files have the same name (e.g. a file encrypted twice), pass `occurrence`
        (0 = first in the list); otherwise Playwright raises because the locator is ambiguous.
        """
        filename = self.page.locator(".file-list__filename", has_text=re.compile(f"^{re.escape(name)}$"))
        items = self.by_test_id(DataTestId.FILE_LIST.value).locator(".file-list__item").filter(has=filename)
        return items if occurrence is None else items.nth(occurrence)

    def file_names(self) -> list[str]:
        return [
            text.strip()
            for text in self.by_test_id(DataTestId.FILE_LIST.value).locator(".file-list__filename").all_inner_texts()
        ]

    def expect_file_names(self, names: list[str]):
        expect(self.by_test_id(DataTestId.FILE_LIST.value).locator(".file-list__filename")).to_have_text(names)

    def select_file(self, name: str, occurrence: int | None = None):
        self.file_list_item(name, occurrence).locator(".file-list__filename").click()
        return self

    def remove_file(self, name: str, occurrence: int | None = None):
        self.file_list_item(name, occurrence).get_by_title("Remove").click()
        return self

    def download_file(self, name: str, occurrence: int | None = None) -> tuple[str, bytes]:
        item = self.file_list_item(name, occurrence)
        return self.expect_download(lambda: item.get_by_title("Download").click())

    def selected_file_name(self) -> str:
        return self.page.locator(".file-list__filename--selected").inner_text().strip()

    def click_reset_button(self):
        self.click_element(DataTestId.RESET_BTN.value)

    def file_info(self) -> dict:
        return {
            "name": self.by_test_id(DataTestId.FILE_INFO_FILENAME.value).inner_text(),
            "modified": self.by_test_id(DataTestId.FILE_INFO_MODIFIED_DATE.value).inner_text(),
            "size": int(self.by_test_id(DataTestId.FILE_INFO_SIZE.value).inner_text()),
            "type": self.by_test_id(DataTestId.FILE_INFO_TYPE.value).inner_text(),
        }

    def expect_selected_file(self, name: str):
        expect(self.by_test_id(DataTestId.FILE_INFO_FILENAME.value)).to_have_text(name)

    # --- editor ----------------------------------------------------------------------------------

    def toggle_editor(self):
        self.click_element(DataTestId.FILE_INFO_EDIT_BTN.value)
        return self

    def editor_textarea(self) -> Locator:
        return self.by_test_id(DataTestId.TEXT_TO_ENCRYPT_TEXTAREA.value)

    def enter_text_to_encrypt(self, text: str):
        self.fill_form(DataTestId.TEXT_TO_ENCRYPT_TEXTAREA.value, text=text, element="textarea")
        return self

    def click_save_file_button(self):
        self.click_element(DataTestId.SAVE_FILE_BTN.value)
        return self

    def click_editor_reset_button(self):
        self.click_element(DataTestId.EDITOR_RESET_BTN.value)
        return self

    def click_editor_pre_button(self):
        self.click_element(DataTestId.EDITOR_PRE_BTN.value)
        return self

    def select_edit_mode(self, mode: str):
        self.select_dropdown_option(DataTestId.EDITOR_EDIT_MODE_DROPDOWN.value, mode, "select")
        return self

    def select_preview_mode(self, mode: str):
        self.select_dropdown_option(DataTestId.EDITOR_PREVIEW_MODE_DROPDOWN.value, mode, "select")
        return self

    def create_text_file(self, text: str):
        """Create a new file, fill it in the editor and save it (the saved file gets selected)."""
        self.click_create_new_button()
        self.enter_text_to_encrypt(text)
        self.click_save_file_button()
        return self

    # --- cryptography ----------------------------------------------------------------------------

    def select_crypto_algorithm(self, algorithm: str):
        self.select_dropdown_option(DataTestId.CRYPTO_ALGO_DROPDOWN.value, value=algorithm, element="select")
        return self

    def select_aes_key_extractability(self, is_extractable: str = "true"):
        self.select_dropdown_option(
            DataTestId.AES_KEY_EXTRACTABILITY_DROPDOWN.value,
            value=is_extractable,
            element="select",
        )
        return self

    def enter_password(self, text: str):
        self.fill_form(DataTestId.PASSWORD_FIELD.value, text=text, element="input")
        return self

    def click_encrypt_button(self):
        self.click_element(DataTestId.ENCRYPT_BTN.value)
        return self

    def click_decrypt_button(self):
        self.click_element(DataTestId.DECRYPT_BTN.value)
        return self

    def click_details(self):
        self.page.click(DataTestId.SUMMARY_BTN.value)

    def crypto_details(self) -> dict:
        """All values shown in the AES "Details" section, by name."""
        fields = self.page.locator("[id^='cryptoInfo_']")
        return {
            field.get_attribute("id").removeprefix("cryptoInfo_"): field.get_attribute("value")
            for field in fields.all()
        }

    def get_aes_key(self):
        return self.page.locator(ElementId.AES_KEY_EXTRACTED_FIELD.value).get_attribute("value")

    def get_auth_tag(self):
        return self.page.locator(ElementId.AUTH_TAG_FIELD.value).get_attribute("value")

    def get_iv(self):
        return self.page.locator(ElementId.IV_FIELD.value).get_attribute("value")

    def get_salt(self):
        return self.page.locator(ElementId.SALT_FIELD.value).get_attribute("value")

    def get_cyphered_text(self, algo: str):
        element_id = (
            ElementId.CYPHERED_TEXT_FIELD_GSM.value
            if algo == EncryptionAlgo.GCM.value
            else ElementId.CYPHERED_TEXT_FIELD_CBC.value
        )
        return self.page.locator(element_id).get_attribute("value")

    def get_encryption_details(self, algo: str):
        encryption_info = EncryptionInfo(
            aes_key=self.get_aes_key(),
            iv=self.get_iv(),
            encrypted_text=self.get_cyphered_text(algo=algo),
        )
        encryption_info.auth_tag = self.get_auth_tag() if algo == EncryptionAlgo.GCM.value else None
        return encryption_info

    def aes_encrypt_selected(self, algo: str, password: str, extractable: bool = False):
        """Encrypt the selected file with AES, wait for the encrypted file to be added + selected."""
        source = self.file_info()["name"]
        self.select_crypto_algorithm(algo)
        self.enter_password(password)
        self.select_aes_key_extractability("true" if extractable else "false")
        self.click_encrypt_button()
        self.expect_selected_file(f"enc-{source}")
        return self

    # --- PGP -------------------------------------------------------------------------------------

    def pgp_enter_passphrase(self, passphrase: str):
        self.fill_form(DataTestId.PGP_PASSPHRASE_FIELD.value, text=passphrase, element="input")
        return self

    def pgp_private_key(self) -> Locator:
        return self.by_test_id(DataTestId.PGP_PRIVATE_KEY_TEXTAREA.value)

    def pgp_public_key(self) -> Locator:
        return self.by_test_id(DataTestId.PGP_PUBLIC_KEY_TEXTAREA.value)

    def pgp_generate_keys(self, passphrase: str = ""):
        self.select_crypto_algorithm(EncryptionAlgo.PGP.value)
        self.pgp_enter_passphrase(passphrase)
        self.click_element(DataTestId.PGP_GENERATE_KEYS_BTN.value)
        expect(self.pgp_private_key()).to_have_value(_PRIVATE_KEY_PATTERN, timeout=15000)
        expect(self.pgp_public_key()).to_have_value(_PUBLIC_KEY_PATTERN)
        return self

    def pgp_keys(self) -> tuple[str, str]:
        return self.pgp_private_key().input_value(), self.pgp_public_key().input_value()

    def pgp_cover(self, name: str) -> Locator:
        return self.by_test_id(f"pgp-{name}-cover")

    def pgp_encrypt_selected(self):
        source = self.file_info()["name"]
        self.select_crypto_algorithm(EncryptionAlgo.PGP.value)
        self.click_encrypt_button()
        self.expect_selected_file(f"enc-{source}")
        return self

    def pgp_decrypt_selected(self):
        source = self.file_info()["name"]
        self.select_crypto_algorithm(EncryptionAlgo.PGP.value)
        self.click_decrypt_button()
        self.expect_selected_file(f"dec-{source}")
        return self


_PRIVATE_KEY_PATTERN = re.compile(
    r"^-----BEGIN PGP PRIVATE KEY BLOCK-----.*-----END PGP PRIVATE KEY BLOCK-----\s*$", re.S
)
_PUBLIC_KEY_PATTERN = re.compile(r"^-----BEGIN PGP PUBLIC KEY BLOCK-----.*-----END PGP PUBLIC KEY BLOCK-----\s*$", re.S)
