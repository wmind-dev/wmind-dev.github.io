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
        browser.close()
        assert not errors, errors
        print(f"Chromium passed {count} entry checks plus switches, reload, anchors and storage/JS fallbacks")
