"""Validate an actual Jekyll output directory (standard library only)."""
from html.parser import HTMLParser
from pathlib import Path
import json
import re
import sys
from urllib.parse import urljoin, urlsplit
from xml.etree import ElementTree as ET

root, base = Path(sys.argv[1]), sys.argv[2].rstrip("/")
paths = ["", "guide.html", "deploy.html"]
expected = {f"{base}/{language}/{p}" for language in ("en", "zh") for p in paths}
sitemap = ET.parse(root / "sitemap.xml")
urls = [loc.text for loc in sitemap.findall("{http://www.sitemaps.org/schemas/sitemap/0.9}url/{http://www.sitemaps.org/schemas/sitemap/0.9}loc")]
assert len(urls) == len(expected) and set(urls) == expected, urls
assert "Sitemap: " + base + "/sitemap.xml" in (root / "robots.txt").read_text().splitlines()
assert not (root / "tests").exists() and not (root / "_optional").exists()


class Page(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tags, self.ld, self.in_ld = [], [], False
    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        self.tags.append((tag, a))
        if tag == "script":
            self.in_ld = a.get("type") == "application/ld+json"
    def handle_endtag(self, tag):
        if tag == "script":
            self.in_ld = False
    def handle_data(self, data):
        if self.in_ld:
            self.ld.append(json.loads(data))


unique_titles, unique_descriptions = set(), set()
for prefix in ("", "en/", "zh/"):
    lang = "zh" if prefix == "zh/" else "en"
    for p in paths:
        file = root / prefix / (p or "index.html")
        s = file.read_text()
        assert "{{" not in s and "{%" not in s and not s.startswith("---"), file
        page = Page()
        page.feed(s)
        canonical, = [a["href"] for t, a in page.tags if t == "link" and a.get("rel") == "canonical"]
        assert canonical == f"{base}/{lang}/{p}", (file, canonical)
        alternates = {a["hreflang"]: a["href"] for t, a in page.tags if t == "link" and a.get("rel") == "alternate"}
        assert alternates == {"en":f"{base}/en/{p}", "zh-CN":f"{base}/zh/{p}", "x-default":f"{base}/{p}"}, file
        tags = {a.get("property", a.get("name")): a.get("content") for t, a in page.tags if t == "meta"}
        assert tags["og:url"] == canonical and tags["twitter:image"] == tags["og:image"] == base + "/assets/editor.webp"
        title = re.search("<title>([^<]+)</title>", s).group(1)
        assert title == tags["og:title"] == tags["twitter:title"], file
        assert tags["description"] == tags["og:description"] == tags["twitter:description"], file
        if prefix:
            unique_titles.add(title)
            unique_descriptions.add(tags["description"])
        assert "once the new release assets" not in s and "正在迁移下载渠道" not in s, file
        links = [a.get("href", "") for t, a in page.tags if t == "a"]
        mobile_tag = "https://github.com/wmind-dev/wmind/releases/tag/mobile-v1.4.1"
        mobile_assets = {f"https://github.com/wmind-dev/wmind/releases/download/mobile-v1.4.1/{name}"
                         for name in ["Wmind-1.4.1-android-release.apk",
                                      "Wmind-1.4.1-android-arm64-v8a.apk",
                                      "Wmind-1.4.1-android-armeabi-v7a.apk", "SHA256SUMS"]}
        actual_mobile = {u for u in links if "/download/mobile-v" in u or "/tag/mobile-v" in u}
        assert actual_mobile == (mobile_assets | {mobile_tag} if not p else {mobile_tag} if p == "guide.html" else set()), file
        if not p or p == "guide.html":
            assert "https://demo.wmind.net" in links, file
        if not p:
            data, = [entry for entry in page.ld if entry["@type"] == "SoftwareApplication"]
            assert data["url"] == canonical and data["downloadUrl"] == canonical + "#download"
            assert data["description"] == tags["description"]
            website, = [entry for entry in page.ld if entry["@type"] == "WebSite"]
            assert website["name"] == "Wmind" and website["url"] == base + "/"
            assert sum("/download/desktop-v" in u for u in links) == 10
        else:
            assert any(a.get("itemtype") == "https://schema.org/BreadcrumbList" for _, a in page.tags)
            assert [a["content"] for _, a in page.tags if a.get("itemprop") == "position"] == ["1", "2"]
            home, = [a["href"] for t, a in page.tags if t=="a" and a.get("itemprop")=="item"]
            assert urljoin(base + "/", home) == f"{base}/{lang}/"
        if p == "deploy.html":
            files = [u for u in links if "/releases/download/" in u]
            assert len(files) == 3 and any(u.endswith("/SHA256SUMS") for u in files), file
        for t, a in page.tags:
            for key in ("href", "src"):
                if key not in a:
                    continue
                url = urlsplit(urljoin(f"{base}/{prefix}{p}", a[key]))
                if url.netloc == urlsplit(base).netloc:
                    relative_path = url.path.removeprefix(urlsplit(base).path).lstrip("/")
                    target = root / relative_path
                    assert target.is_file() or (target / "index.html").is_file(), (file, a[key])
assert len(unique_titles) == len(unique_descriptions) == 6
print("Verified sitemap, robots, SEO metadata and internal links for all nine entries on", base)
