import base64

from playwright.sync_api import expect

from tests.constants import DataTestId

# 1x1 red PNG
PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8DwHwAFBQIAX8jx0gAAAABJRU5ErkJggg=="
)


def html_preview(cryptic_page):
    return cryptic_page.by_test_id(DataTestId.EDITOR_HTML_PREVIEW.value)


def img_preview(cryptic_page):
    return cryptic_page.by_test_id(DataTestId.EDITOR_IMG_PREVIEW.value)


def test_edit_and_save_new_file(cryptic_page):
    cryptic_page.click_create_new_button()
    cryptic_page.enter_text_to_encrypt("Hello world ✨")
    cryptic_page.click_save_file_button()
    cryptic_page.expect_file_names(["new-file-1", "new-new-file-1"])
    cryptic_page.expect_selected_file("new-new-file-1")
    info = cryptic_page.file_info()
    assert info["size"] == len("Hello world ✨".encode())
    assert info["type"] == "text/plain"
    expect(cryptic_page.editor_textarea()).to_have_value("Hello world ✨")
    _, data = cryptic_page.download_file("new-new-file-1")
    assert data.decode() == "Hello world ✨"
    # the original file is unchanged
    _, original = cryptic_page.download_file("new-file-1")
    assert original == b""


def test_edit_uploaded_file(cryptic_page):
    cryptic_page.upload_file("notes.txt", b"line 1\nline 2", "text/plain")
    expect(cryptic_page.editor_textarea()).to_have_count(0)
    cryptic_page.toggle_editor()
    expect(cryptic_page.editor_textarea()).to_have_value("line 1\nline 2")
    cryptic_page.enter_text_to_encrypt("line 1\nline 2\nline 3")
    cryptic_page.click_save_file_button()
    cryptic_page.expect_selected_file("new-notes.txt")
    _, data = cryptic_page.download_file("new-notes.txt")
    assert data == b"line 1\nline 2\nline 3"
    # the "Edit" button toggles the editor
    cryptic_page.toggle_editor()
    expect(cryptic_page.editor_textarea()).to_have_count(0)


def test_editor_reset_restores_original_content(cryptic_page):
    cryptic_page.upload_file("notes.txt", b"original", "text/plain")
    cryptic_page.toggle_editor()
    cryptic_page.enter_text_to_encrypt("changed")
    cryptic_page.click_editor_reset_button()
    expect(cryptic_page.editor_textarea()).to_have_value("original")


def test_editor_wrap_with_pre(cryptic_page):
    cryptic_page.click_create_new_button()
    cryptic_page.enter_text_to_encrypt("code")
    cryptic_page.click_editor_pre_button()
    expect(cryptic_page.editor_textarea()).to_have_value("<pre>\ncode\n</pre>\n")


def test_editor_switches_content_when_another_file_is_selected(cryptic_page):
    cryptic_page.upload_file("a.txt", b"content a")
    cryptic_page.upload_file("b.txt", b"content b")
    cryptic_page.toggle_editor()
    expect(cryptic_page.editor_textarea()).to_have_value("content b")
    cryptic_page.select_file("a.txt")
    expect(cryptic_page.editor_textarea()).to_have_value("content a")


def test_html_file_gets_text_editor_and_sandboxed_preview(cryptic_page):
    html = b"<h1 id='x'>Title</h1><script>parent.document.title = 'pwned'; document.body.innerHTML='ran'</script>"
    cryptic_page.upload_file("page.html", html, "text/html")
    cryptic_page.toggle_editor()
    expect(cryptic_page.editor_textarea()).to_have_value(html.decode())
    preview = html_preview(cryptic_page)
    expect(preview).to_be_visible()
    iframe = preview.locator("iframe")
    # the preview must stay fully sandboxed: untrusted (decrypted) html must not run scripts
    expect(iframe).to_have_attribute("sandbox", "")
    frame = cryptic_page.page.frame_locator(f"[data-testid='{DataTestId.EDITOR_HTML_PREVIEW.value}'] iframe")
    expect(frame.locator("h1")).to_have_text("Title")
    expect(frame.locator("body")).not_to_have_text("ran")
    expect(cryptic_page.page).to_have_title("Cryptic")

    # the preview follows the editor content
    cryptic_page.enter_text_to_encrypt("<p>edited</p>")
    expect(frame.locator("p")).to_have_text("edited")


def test_image_file_gets_image_preview(cryptic_page):
    cryptic_page.upload_file("pixel.png", PNG, "image/png")
    cryptic_page.toggle_editor()
    img = img_preview(cryptic_page).locator("img")
    expect(img).to_be_visible()
    assert img.get_attribute("src").startswith("blob:")
    assert img.evaluate("img => img.complete && img.naturalWidth") == 1
    expect(cryptic_page.editor_textarea()).to_have_count(0)


def test_text_file_gets_text_editor_without_preview(cryptic_page):
    cryptic_page.upload_file("data.json", b"{}", "application/json")
    cryptic_page.toggle_editor()
    expect(cryptic_page.editor_textarea()).to_have_value("{}")
    expect(html_preview(cryptic_page)).to_have_count(0)
    expect(img_preview(cryptic_page)).to_have_count(0)


def test_large_file_is_not_opened_automatically(cryptic_page):
    cryptic_page.upload_file("big.txt", b"x" * (1024 * 1024 + 1), "text/plain")
    cryptic_page.toggle_editor()
    expect(cryptic_page.editor_textarea()).to_have_count(0)
    # ...but can be opened on demand
    cryptic_page.select_edit_mode("text")
    expect(cryptic_page.editor_textarea()).to_be_visible()


def test_edit_and_preview_modes_can_be_selected(cryptic_page):
    cryptic_page.click_create_new_button()
    cryptic_page.enter_text_to_encrypt("<b>bold</b>")
    cryptic_page.select_preview_mode("html")
    frame = cryptic_page.page.frame_locator(f"[data-testid='{DataTestId.EDITOR_HTML_PREVIEW.value}'] iframe")
    expect(frame.locator("b")).to_have_text("bold")
    cryptic_page.select_preview_mode("false")
    expect(html_preview(cryptic_page)).to_have_count(0)
    cryptic_page.select_edit_mode("false")
    expect(cryptic_page.editor_textarea()).to_have_count(0)
    cryptic_page.select_edit_mode("text")
    expect(cryptic_page.editor_textarea()).to_have_value("<b>bold</b>")
