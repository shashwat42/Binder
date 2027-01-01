"""Exercise a temporary, actually installed Firefox add-on in an isolated profile."""
from contextlib import contextmanager
import importlib.util
import json
import os
from pathlib import Path
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import time
import unittest

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.common.action_chains import ActionChains
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.firefox.options import Options
from selenium.webdriver.firefox.service import Service
from selenium.webdriver.support.ui import WebDriverWait

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = ROOT / "tests/fixtures/files"
UUID = "b1de0000-0000-4000-8000-000000000001"
WORKSPACE_URL = f"moz-extension://{UUID}/workspace.html"


class FirefoxTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        spec = importlib.util.spec_from_file_location("build_extension", ROOT / "scripts/build-extension.py")
        builder = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(builder)
        archive = builder.build(ROOT / "dist/firefox")
        options = Options()
        options.add_argument("-headless")
        if os.environ.get("FIREFOX_BINARY"):
            options.binary_location = os.environ["FIREFOX_BINARY"]
        if os.environ.get("FIREFOX_VERSION"):
            options.browser_version = os.environ["FIREFOX_VERSION"]
        options.set_preference("extensions.webextensions.uuids", json.dumps({"binder@shashwat42.github.io": UUID}))
        options.set_preference("browser.shell.checkDefaultBrowser", False)
        options.set_preference("datareporting.policy.dataSubmissionEnabled", False)
        options.set_preference("toolkit.telemetry.enabled", False)
        cls.downloads = tempfile.TemporaryDirectory()
        options.set_preference("browser.download.folderList", 2)
        options.set_preference("browser.download.dir", cls.downloads.name)
        options.set_preference("browser.download.useDownloadDir", True)
        options.set_preference("browser.download.alwaysOpenPanel", False)
        service = Service(executable_path=os.environ.get("GECKODRIVER"), service_args=["--allow-system-access"])
        cls.driver = webdriver.Firefox(options=options, service=service)
        cls.driver.set_window_size(1450, 1000)
        cls.driver.set_script_timeout(15)
        cls.driver.install_web_extension(str(archive), permanent=False)
        cls.wait = WebDriverWait(cls.driver, 30)

    @classmethod
    def tearDownClass(cls):
        if getattr(cls, "driver", None):
            cls.driver.quit()
        if getattr(cls, "downloads", None):
            cls.downloads.cleanup()

    def setUp(self):
        self.driver.switch_to.default_content()
        self.driver.get(WORKSPACE_URL)
        self.wait.until(lambda d: d.find_element(By.ID, "welcome").is_displayed())

    @contextmanager
    def preview(self):
        self.driver.switch_to.frame(self.driver.find_element(By.CSS_SELECTOR, "#document iframe"))
        try:
            yield
        finally:
            self.driver.switch_to.default_content()

    def pick(self, name):
        path = FIXTURES / name if not Path(name).is_absolute() else Path(name)
        self.driver.find_element(By.ID, "picker").send_keys(str(path))
        self.wait.until(lambda d: d.find_element(By.ID, "filename").text == path.name)
        self.wait.until(lambda d: len(d.find_elements(By.CSS_SELECTOR, "#document iframe")) == 1)

    def opened(self, name):
        self.pick(name)
        with self.preview():
            self.wait.until(lambda d: d.execute_script("return window.vwShown === true"))
            self.assertEqual(self.driver.execute_script("return typeof browser"), "undefined")
            self.assertEqual(self.driver.execute_script("return typeof chrome"), "undefined")

    def test_home_is_dark_and_session_only(self):
        self.assertEqual(self.driver.execute_script("return getComputedStyle(document.documentElement).backgroundColor"), "rgb(34, 34, 38)")
        self.assertEqual(self.driver.find_element(By.ID, "file-count").text, "0")
        out = ROOT / "dist/review"
        out.mkdir(exist_ok=True)
        self.driver.save_screenshot(str(out / "firefox-workspace.png"))

    def test_portable_document_formats_render_without_extension_apis(self):
        for name in ("plain.txt", "report.docx", "budget.xlsx", "deck.pptx", "notes.md", "almanac.epub", "memo.rtf", "letter.odt", "legacy.doc"):
            with self.subTest(format=name):
                self.opened(name)
                with self.preview():
                    self.assertGreater(len(self.driver.find_element(By.TAG_NAME, "body").text.strip()), 10)

    def test_pdf_uses_a_real_worker_and_reports_pages(self):
        self.opened("six-pages.pdf")
        self.wait.until(lambda d: d.find_element(By.ID, "page-total").text == "of 6")
        with self.preview():
            self.assertTrue(self.driver.execute_script("return pdfjsLib.GlobalWorkerOptions.workerPort instanceof Worker"))
            self.assertTrue(self.driver.execute_script("return document.querySelectorAll('canvas').length > 0"))
        page = self.driver.find_element(By.ID, "page-number")
        page.clear(); page.send_keys("3")
        self.driver.find_element(By.CSS_SELECTOR, "#page-form button").click()
        with self.preview():
            self.wait.until(lambda d: d.execute_script("return window.scrollY > 100"))
        self.driver.save_screenshot(str(ROOT / "dist/review/firefox-pdf.png"))

    def test_pdf_packaged_cmaps_fonts_and_wasm_decoders(self):
        for name in ("cjk.pdf", "embedded-font.pdf", "jpx.pdf", "jbig2.pdf"):
            with self.subTest(format=name):
                self.opened(name)
                with self.preview():
                    self.assertTrue(self.driver.execute_script("return [...document.querySelectorAll('canvas')].some(c => c.width > 0 && c.height > 0)"))
                    errors = self.driver.execute_script("return document.querySelector('#vw-status').classList.contains('vw-error')")
                    self.assertFalse(errors)
                    if name == "cjk.pdf":
                        self.wait.until(lambda d: "你好世界" in d.execute_script("return [...document.querySelectorAll('.textLayer')].map(e=>e.textContent).join('')"))
                    if name in ("jpx.pdf", "jbig2.pdf"):
                        fraction = self.driver.execute_script("""
                          const c = document.querySelector('#pages .pg canvas');
                          const pixels = c.getContext('2d').getImageData(0,0,c.width,c.height).data;
                          let ink = 0; for(let i=0;i<pixels.length;i+=4) if(pixels[i]!==255 || pixels[i+1]!==255 || pixels[i+2]!==255) ink++;
                          return ink / (pixels.length / 4);
                        """)
                        self.assertGreater(fraction, .02, f"{name} decoded to a blank page")

    def test_password_protected_pdf(self):
        self.pick("encrypted.pdf")
        with self.preview():
            field = self.wait.until(lambda d: d.find_element(By.ID, "vw-pw"))
            field.send_keys("gander")
            self.driver.find_element(By.CSS_SELECTOR, ".vw-ask-btn").click()
            self.wait.until(lambda d: d.execute_script("return window.vwShown === true"))
            self.assertEqual(self.driver.find_elements(By.ID, "vw-pw"), [])

    def test_search_document_night_mode_and_zoom(self):
        self.opened("report.docx")
        self.driver.find_element(By.ID, "search-toggle").click()
        self.driver.find_element(By.ID, "query").send_keys("report")
        self.wait.until(lambda d: d.find_element(By.ID, "matches").text not in ("", "0 of 0"))
        self.driver.find_element(By.ID, "night").click()
        with self.preview():
            self.wait.until(lambda d: d.execute_script("return document.documentElement.classList.contains('vw-night')"))
        self.driver.find_element(By.ID, "zoom").send_keys("150%")
        self.driver.execute_script("document.getElementById('zoom').dispatchEvent(new Event('change'))")
        with self.preview():
            self.wait.until(lambda d: d.execute_script("return document.documentElement.style.zoom === '1.5'"))

    def test_find_shortcut_from_the_document_focuses_shell_search(self):
        self.opened("plain.txt")
        with self.preview():
            self.driver.find_element(By.TAG_NAME, "body").click()
            ActionChains(self.driver).key_down(Keys.CONTROL).send_keys("f").key_up(Keys.CONTROL).perform()
        self.wait.until(lambda d: d.find_element(By.ID, "search").is_displayed())
        self.assertEqual(self.driver.execute_script("return document.activeElement.id"), "query")

    def test_save_original_preserves_file_bytes_without_download_permission(self):
        self.opened("plain.txt")
        self.driver.find_element(By.ID, "save").click()
        target = Path(self.downloads.name) / "plain.txt"
        self.wait.until(lambda d: target.exists() and target.stat().st_size == (FIXTURES / "plain.txt").stat().st_size)
        self.assertEqual(target.read_bytes(), (FIXTURES / "plain.txt").read_bytes())

    def test_bom_marked_text_uses_the_existing_paged_decoder(self):
        for name in ("utf16le.txt", "utf16be.txt"):
            self.opened(name)
            with self.preview():
                text = self.driver.find_element(By.ID, "content").text
                self.assertNotIn("\ufffd", text)
                self.assertNotIn("\x00", text)
                self.assertGreater(len(text), 5)

    def test_switch_close_and_reload_discard_session_files(self):
        self.opened("plain.txt"); self.opened("report.docx")
        self.assertEqual(self.driver.find_element(By.ID, "file-count").text, "2")
        self.driver.find_elements(By.CSS_SELECTOR, "#files button")[0].click()
        self.wait.until(lambda d: d.find_element(By.ID, "filename").text == "plain.txt")
        self.driver.find_element(By.ID, "close").click()
        self.wait.until(lambda d: d.find_element(By.ID, "filename").text == "report.docx")
        self.driver.refresh()
        self.wait.until(lambda d: d.find_element(By.ID, "file-count").text == "0")
        self.assertEqual(self.driver.find_elements(By.CSS_SELECTOR, "#document iframe"), [])

    def test_unsupported_file_does_not_displace_current_preview(self):
        self.opened("plain.txt")
        self.driver.find_element(By.ID, "picker").send_keys(str(FIXTURES / "archive.zip"))
        self.wait.until(lambda d: "not in the browser preview" in d.find_element(By.ID, "status").text)
        self.assertEqual(self.driver.find_element(By.ID, "filename").text, "plain.txt")
        self.assertEqual(self.driver.find_element(By.ID, "file-count").text, "1")

    def test_drop_opens_a_document_and_ignores_forged_window_messages(self):
        self.driver.execute_script("""
          const data = new DataTransfer(); data.items.add(new File(['A local dropped note.'], 'dropped.txt', {type:'text/plain'}));
          window.dispatchEvent(new DragEvent('drop', {dataTransfer:data}));
        """)
        self.wait.until(lambda d: d.find_element(By.ID, "filename").text == "dropped.txt")
        self.driver.execute_script("window.postMessage({type:'event',value:'page 999 999'}, '*')")
        self.assertFalse(self.driver.find_element(By.ID, "page-form").is_displayed())

    def test_untrusted_markdown_cannot_reach_parent_or_network(self):
        requests = []

        class Canary(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_GET(self):
                requests.append(self.path)
                self.send_response(404); self.end_headers()

        server = ThreadingHTTPServer(("127.0.0.1", 0), Canary)
        thread = threading.Thread(target=server.serve_forever, daemon=True); thread.start()
        try:
            with tempfile.TemporaryDirectory() as folder:
                path = Path(folder) / "untrusted.md"
                url = f"http://127.0.0.1:{server.server_port}/blocked"
                path.write_text(f'# Local security fixture\n<script>parent.document.title="changed"</script>\n![Blocked]({url})')
                self.opened(str(path))
                with self.preview():
                    self.assertTrue(self.driver.execute_script("try { void parent.document; return false; } catch(e) { return true; }"))
                    self.assertTrue(self.driver.execute_async_script("const done=arguments[arguments.length-1]; fetch(arguments[0]).then(()=>done(false),()=>done(true));", url))
                time.sleep(.2)
                self.assertEqual(requests, [])
                self.assertEqual(self.driver.title, "untrusted.md — Binder")
        finally:
            server.shutdown(); server.server_close(); thread.join()


if __name__ == "__main__":
    unittest.main()
