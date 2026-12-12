from playwright.sync_api import expect

from tests.constants import FILE_MAX_SIZE, DataTestId


def test_create_new_file(cryptic_page):
    cryptic_page.click_create_new_button()
    cryptic_page.expect_file_names(["new-file-1"])
    assert cryptic_page.selected_file_name() == "new-file-1"
    info = cryptic_page.file_info()
    assert info["name"] == "new-file-1"
    assert info["size"] == 0
    assert info["type"] == "text/plain"
    assert info["modified"] and info["modified"] != "Invalid Date"
    # a new file opens the editor right away
    expect(cryptic_page.editor_textarea()).to_be_visible()

    cryptic_page.click_create_new_button()
    cryptic_page.expect_file_names(["new-file-1", "new-file-2"])
    assert cryptic_page.selected_file_name() == "new-file-2"


def test_upload_file_with_file_input(cryptic_page):
    cryptic_page.upload_file("notes.txt", b"hello file", "text/plain")
    cryptic_page.expect_file_names(["notes.txt"])
    info = cryptic_page.file_info()
    assert (info["name"], info["size"], info["type"]) == ("notes.txt", 10, "text/plain")
    # an uploaded file does not open the editor
    expect(cryptic_page.editor_textarea()).to_have_count(0)


def test_upload_file_with_choose_file_button(cryptic_page):
    cryptic_page.upload_file_via_chooser("data.json", b'{"a": 1}', "application/json")
    cryptic_page.expect_file_names(["data.json"])
    info = cryptic_page.file_info()
    assert (info["name"], info["size"], info["type"]) == ("data.json", 8, "application/json")


def test_files_larger_than_limit_are_rejected(cryptic_page, tmp_path):
    big = tmp_path / "big.bin"
    with big.open("wb") as f:
        f.truncate(FILE_MAX_SIZE + 1)
    cryptic_page.by_test_id(DataTestId.DROPZONE_FILE_INPUT.value).set_input_files(big)
    assert cryptic_page.wait_for_dialog() == "max. 50MB"
    cryptic_page.expect_file_names([])


def test_select_file_from_list(cryptic_page):
    cryptic_page.upload_file("a.txt", b"a")
    cryptic_page.upload_file("bb.txt", b"bb")
    cryptic_page.expect_file_names(["a.txt", "bb.txt"])
    assert cryptic_page.selected_file_name() == "bb.txt"
    cryptic_page.select_file("a.txt")
    cryptic_page.expect_selected_file("a.txt")
    assert cryptic_page.file_info()["size"] == 1
    assert cryptic_page.selected_file_name() == "a.txt"


def test_remove_files_from_list(cryptic_page):
    for name in ["a.txt", "b.txt", "c.txt"]:
        cryptic_page.upload_file(name, name.encode())
    # removing a file that is not selected keeps the selection
    cryptic_page.remove_file("a.txt")
    cryptic_page.expect_file_names(["b.txt", "c.txt"])
    cryptic_page.expect_selected_file("c.txt")
    # removing the selected file selects the previous one
    cryptic_page.remove_file("c.txt")
    cryptic_page.expect_file_names(["b.txt"])
    cryptic_page.expect_selected_file("b.txt")
    # removing the last file deselects
    cryptic_page.remove_file("b.txt")
    cryptic_page.expect_file_names([])
    expect(cryptic_page.by_test_id(DataTestId.FILE_INFO_FILENAME.value)).to_have_count(0)


def test_remove_first_selected_file_selects_next(cryptic_page):
    cryptic_page.upload_file("a.txt", b"a")
    cryptic_page.upload_file("b.txt", b"b")
    cryptic_page.select_file("a.txt")
    cryptic_page.remove_file("a.txt")
    cryptic_page.expect_file_names(["b.txt"])
    cryptic_page.expect_selected_file("b.txt")


def test_download_file_from_list(cryptic_page):
    content = bytes(range(256)) * 4
    cryptic_page.upload_file("binary.bin", content, "application/octet-stream")
    name, data = cryptic_page.download_file("binary.bin")
    assert name == "binary.bin"
    assert data == content


def test_reset_form(cryptic_page):
    cryptic_page.upload_file("a.txt", b"a")
    cryptic_page.click_create_new_button()
    cryptic_page.click_reset_button()
    cryptic_page.expect_file_names([])
    expect(cryptic_page.by_test_id(DataTestId.FILE_INFO_FILENAME.value)).to_have_count(0)
    expect(cryptic_page.by_test_id(DataTestId.RESET_BTN.value)).to_have_count(0)


def test_cancelled_file_dialog_does_nothing(cryptic_page):
    with cryptic_page.page.expect_file_chooser() as fc_info:
        cryptic_page.click_element(DataTestId.UPLOAD_FILE_BTN.value)
    fc_info.value.set_files([])
    cryptic_page.page.wait_for_timeout(300)
    cryptic_page.expect_file_names([])
