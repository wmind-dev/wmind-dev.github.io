"""Exercise the browser's real redirects and language links against a local build."""
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import os
from pathlib import Path
import json
from shutil import which
import sys
import threading
from playwright.sync_api import sync_playwright, expect


class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *_): pass
    def copyfile(self, source, outputfile):
        # During a locale redirect Chromium may cancel in-flight asset requests.
        try:
            super().copyfile(source, outputfile)
        except (BrokenPipeError, ConnectionResetError):
            pass


root = Path(sys.argv[1]).resolve()
assert (root / "sitemap.xml").read_text().startswith("<?xml")
with ThreadingHTTPServer(("127.0.0.1", 0), partial(Quiet, directory=root)) as http:
    threading.Thread(target=http.serve_forever, daemon=True).start()
    origin = f"http://127.0.0.1:{http.server_port}"
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.environ.get("CHROMIUM") or which("chromium"))
        errors = []
        count = 0
        def context(locale, js=True, init=None):
            ctx = browser.new_context(locale=locale, java_script_enabled=js)
            if init:
                ctx.add_init_script(init)
            # Download refresh is unrelated. Run the entire check without external requests.
            ctx.route("**/*", lambda route: route.continue_() if route.request.url.startswith(origin + "/") else route.abort())
            tab = ctx.new_page()
            tab.on("pageerror", lambda exc: errors.append(str(exc)))
            return ctx, tab
        def visit(tab, path, dest, lang):
            global count
            tab.goto(origin + path, wait_until="commit")
            expect(tab).to_have_url(origin + dest)
            expect(tab.locator("html")).to_have_attribute("lang", lang)
            expect(tab.locator("h1")).to_be_visible()
            count += 1

        # All public neutral entry points select the first supported browser language.
        for loc, lang, pref in [("en-GB", "en", ""), ("zh-TW", "zh-CN", "zh/"), ("fr-FR", "en", "")]:
            ctx, tab = context(loc)
            for path in ["", "guide.html", "deploy.html"]:
                visit(tab, "/" + path, "/" + pref + path, lang)
            ctx.close()
        for languages, prefix in [(["fr-CA", "zh-HK", "en-US"], "zh/"), (["de", "en", "zh"], "")]:
            ctx, tab = context("fr-FR", init="Object.defineProperty(navigator,'languages',{get:()=>"+json.dumps(languages)+"})")
            visit(tab, "/?a=1#download", "/" + prefix + "?a=1#download", "zh-CN" if prefix else "en")
            ctx.close()

        ctx, tab = context("zh-CN")
        visit(tab, "/guide.html?q=1#sync", "/zh/guide.html?q=1#sync", "zh-CN")
        tab.locator("a.language").click()
        expect(tab).to_have_url(origin + "/en/guide.html?q=1#sync")
        visit(tab, "/", "/", "en")  # manual English persists
        visit(tab, "/zh/deploy.html", "/zh/deploy.html", "zh-CN")  # explicit URL overrides preference
        ctx.close()

        ctx, tab = context("en-US")
        visit(tab, "/en/guide.html?from=site#files", "/en/guide.html?from=site#files", "en")
        tab.locator("a.language").click()
        expect(tab).to_have_url(origin + "/zh/guide.html?from=site#files")
        visit(tab, "/", "/zh/", "zh-CN")  # manual Chinese persists
        tab.reload()
        expect(tab).to_have_url(origin + "/zh/")
        ctx.close()

        ctx, tab = context("zh-HK", init="Object.defineProperty(window,'localStorage',{get:()=>{throw new Error('not available')}})")
        visit(tab, "/deploy.html?x=2#storage", "/zh/deploy.html?x=2#storage", "zh-CN")
        tab.locator("a.language").click()
        expect(tab).to_have_url(origin + "/en/deploy.html?x=2#storage")
        ctx.close()

        ctx, tab = context("zh-CN", js=False)
        for path in ["", "guide.html", "deploy.html"]:
            visit(tab, "/" + path, "/" + path, "en")
        tab.locator("a.language").click()
        expect(tab).to_have_url(origin + "/zh/deploy.html")
        expect(tab.locator("html")).to_have_attribute("lang", "zh-CN")
        ctx.close()
        # All four CTAs fit without horizontal clipping or overlap. The external
        # demo link is first in both language variants; navigate rather than merely
        # reading href. Intercept the actual request so local tests are repeatable.
        demo_target = 'https://demo.wmind.net/'
        for locale, path, labels in [
            ('en-US', '/en/', ['Live Demo', 'Self-host', 'Desktop', 'Mobile']),
            ('zh-CN', '/zh/', ['在线演示', '服务端部署', '桌面端下载', '移动端下载']),
        ]:
            ctx, tab = context(locale)
            ctx.route(demo_target, lambda route: route.fulfill(status=200, content_type='text/html', body='<title>Demo target</title>'))
            for width in (320, 390, 640, 768, 820, 1440):
                tab.set_viewport_size({'width': width, 'height': 900})
                visit(tab, path, path, 'en' if locale.startswith('en') else 'zh-CN')
                buttons = tab.locator('.hero .actions a')
                assert [text.strip() for text in buttons.all_text_contents()] == labels
                assert buttons.first.get_attribute('href') == 'https://demo.wmind.net'
                assert buttons.nth(1).get_attribute('href') == './deploy.html'
                boxes = [button.bounding_box() for button in buttons.all()]
                assert all(box and box['width'] > 0 and 0 <= box['x'] and box['x'] + box['width'] <= width + 1 for box in boxes), (locale, width, boxes)
                assert tab.locator('.hero .actions').evaluate('(el) => el.scrollWidth <= el.clientWidth + 1')
                for i, a in enumerate(boxes):
                    for b in boxes[i+1:]:
                        assert a['x'] + a['width'] <= b['x'] + 1 or b['x'] + b['width'] <= a['x'] + 1 or a['y'] + a['height'] <= b['y'] + 1 or b['y'] + b['height'] <= a['y'] + 1, (locale, width, boxes)
                if width <= 768:
                    assert abs(boxes[0]['y']-boxes[1]['y']) < 1 and abs(boxes[2]['y']-boxes[3]['y']) < 1 and boxes[2]['y'] > boxes[0]['y'], (locale, width, boxes)
                buttons.first.focus()
                tab.keyboard.press('Enter')
                expect(tab).to_have_url(demo_target)
                expect(tab).to_have_title('Demo target')
            ctx.close()
        browser.close()
        assert not errors, errors
        print(f"Chromium passed {count} entry checks plus switches, reload, anchors and storage/JS fallbacks")
