"""Verify the committed website and its internal file references."""

import re
from html.parser import HTMLParser
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import unquote, urljoin, urlsplit
from xml.etree import ElementTree as ET

from build import ATOM, PUBLIC, ROOT, SITE, build

CSS_URL = re.compile(r"""url\(\s*['"]?(.*?)['"]?\s*\)""", re.I)
REQUIRED = ("index.html", "about/index.html", "profile/index.html", "404.html", "feed.xml")


class References(HTMLParser):
    def __init__(self):
        super().__init__()
        self.urls = set()

    def handle_starttag(self, tag, attributes):
        attrs = dict(attributes)
        for key in ("href", "src", "xlink:href", "poster"):
            if attrs.get(key):
                self.urls.add(attrs[key])
        if attrs.get("style"):
            self.urls.update(CSS_URL.findall(attrs["style"]))
        if tag == "meta" and (attrs.get("http-equiv") or "").lower() == "refresh":
            target = re.fullmatch(r"\s*\d+\s*;\s*url\s*=\s*(.+)", attrs.get("content") or "", re.I)
            if not target or urlsplit(target[1]).scheme not in ("http", "https"):
                raise ValueError("Invalid redirect target")
            self.urls.add(target[1])


def files(directory):
    return {file.relative_to(directory).as_posix(): file
            for file in directory.rglob("*") if file.is_file()}


def has_target(site_files, path):
    relative = unquote(path).lstrip("/")
    index = (relative.rstrip("/") + "/" if relative else "") + "index.html"
    return relative in site_files or index in site_files


def verify_links(site_files):
    failures = set()
    origin = SITE["origin"]
    for path, file in site_files.items():
        if file.suffix == ".html":
            references = References()
            references.feed(file.read_text(encoding="utf-8"))
            urls = references.urls
        elif file.suffix == ".css":
            urls = CSS_URL.findall(file.read_text(encoding="utf-8"))
        else:
            continue
        route = path.removesuffix("index.html") if file.name == "index.html" else path
        for url in urls:
            target = urlsplit(urljoin(f"{origin}/{route}", url))
            if target.scheme not in ("http", "https"):
                continue
            if not target.hostname:
                failures.add(f"{path} -> {url}")
                continue
            if target.hostname != urlsplit(origin).hostname:
                continue
            if not has_target(site_files, target.path):
                failures.add(f"{path} -> {url}")
    return failures


def main():
    committed = files(PUBLIC)
    with TemporaryDirectory() as temporary:
        destination = Path(temporary) / "public"
        build(destination)
        generated = files(destination)
        problems = [
            *(f"Missing generated file: {path}" for path in sorted(generated.keys() - committed.keys())),
            *(f"Unexpected public file: {path}" for path in sorted(committed.keys() - generated.keys())),
            *(f"Out of date: {path}" for path in sorted(generated.keys() & committed.keys())
              if generated[path].read_bytes() != committed[path].read_bytes()),
        ]
    problems.extend(f"Missing required page: {path}" for path in REQUIRED if path not in committed)
    problems.extend(f"Broken site reference: {link}" for link in sorted(verify_links(committed)))
    if "feed.xml" in committed:
        root = ET.parse(committed["feed.xml"]).getroot()
        if root.tag != f"{{{ATOM}}}feed":
            problems.append("Invalid Atom feed")
        for link in root.findall(f"{{{ATOM}}}entry/{{{ATOM}}}link"):
            url = urlsplit(link.attrib["href"])
            if url.netloc != urlsplit(SITE["origin"]).netloc or not has_target(committed, url.path):
                problems.append(f"Broken feed entry: {link.attrib['href']}")
    if problems:
        raise SystemExit("\n".join(problems))
    print(f"Checked {len(committed)} public files")


if __name__ == "__main__":
    main()
