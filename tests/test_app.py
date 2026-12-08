from urllib.parse import urlparse

from playwright.sync_api import expect

from tests.constants import DataTestId


def test_app_loads_and_is_served_by_service_worker(cryptic_page):
    page = cryptic_page.page
    expect(page).to_have_title("Cryptic")
    expect(page.get_by_text("🔐 Cryptic")).to_be_visible()
    expect(page.get_by_role("link", name="Github")).to_have_attribute(
        "href", "https://github.com/the-human-guy/cryptic"
    )
    # the JSX sources are transpiled by the service worker, so it must control the page
    assert page.evaluate("!!navigator.serviceWorker.controller")
    # nothing selected yet: no file info / cryptography panels
    expect(cryptic_page.by_test_id(DataTestId.FILE_INFO_FILENAME.value)).to_have_count(0)
    expect(cryptic_page.by_test_id(DataTestId.CRYPTO_ALGO_DROPDOWN.value)).to_have_count(0)
    expect(cryptic_page.by_test_id(DataTestId.RESET_BTN.value)).to_have_count(0)


def test_app_works_after_reload(cryptic_page):
    cryptic_page.reload()
    cryptic_page.reload()
    cryptic_page.click_create_new_button()
    cryptic_page.expect_file_names(["new-file-1"])


def test_app_works_when_page_bypasses_service_worker(cryptic_page):
    """A hard reload (Shift+F5) loads the page without the service worker: the app must still start."""
    page = cryptic_page.page
    # Page.reload(ignoreCache) is Chrome's Shift+Reload, which bypasses the service worker
    cdp = page.context.new_cdp_session(page)
    with page.expect_event("load"):
        cdp.send("Page.reload", {"ignoreCache": True})
    assert page.evaluate("performance.getEntriesByType('navigation')[0].workerStart") == 0
    cryptic_page.wait_until_loaded()


def test_no_third_party_scripts_are_loaded(cryptic_page):
    app_origin = urlparse(cryptic_page.url).netloc
    cryptic_page.click_create_new_button()
    page_resources = cryptic_page.page.evaluate(
        "performance.getEntriesByType('resource').map(e => [e.name, e.initiatorType])"
    )
    for url, initiator in page_resources:
        if initiator in ("script", "other", "fetch", "xmlhttprequest"):
            assert urlparse(url).netloc == app_origin, f"third-party script/request: {url}"
    external = [url for url in cryptic_page.requests if urlparse(url).netloc not in (app_origin, "")]
    # only web fonts may be loaded from elsewhere
    assert all(urlparse(url).netloc in ("fonts.googleapis.com", "fonts.gstatic.com") for url in external), external


def test_content_security_policy_blocks_foreign_scripts(cryptic_page):
    page = cryptic_page.page
    blocked = page.evaluate(
        """() => new Promise((resolve) => {
            document.addEventListener('securitypolicyviolation', (e) => resolve(e.violatedDirective), { once: true })
            const s = document.createElement('script')
            s.src = 'https://example.com/evil.js'
            document.body.appendChild(s)
            setTimeout(() => resolve(null), 3000)
        })"""
    )
    assert blocked and blocked.startswith("script-src")


def test_password_input_can_be_revealed(cryptic_page):
    cryptic_page.click_create_new_button()
    cryptic_page.select_crypto_algorithm("GCM")
    password = cryptic_page.by_test_id(DataTestId.PASSWORD_FIELD.value)
    expect(password).to_have_attribute("type", "password")
    reveal = password.locator("xpath=following-sibling::div")
    reveal.click()
    expect(password).to_have_attribute("type", "text")
    reveal.click()
    expect(password).to_have_attribute("type", "password")
