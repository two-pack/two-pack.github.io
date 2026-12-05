"""Render the website using only the Python standard library."""

import json
import re
import shutil
from datetime import date, datetime
from html import escape, unescape
from pathlib import Path
from string import Template
from tempfile import TemporaryDirectory
from urllib.parse import quote, urlsplit
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
PUBLIC = ROOT / "public"
SITE = json.loads((ROOT / "site.json").read_text(encoding="utf-8"))
ATOM = "http://www.w3.org/2005/Atom"
MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()


def render(name, **values):
    source = (ROOT / "templates" / f"{name}.html").read_text(encoding="utf-8")
    return Template(source).substitute(values)


def entries(kind):
    for folder in sorted((ROOT / "content" / kind).iterdir()):
        if not folder.is_dir():
            continue
        entry = json.loads((folder / "meta.json").read_text(encoding="utf-8"))
        body = (folder / "body.html").read_text(encoding="utf-8")
        if not entry["title"].strip():
            raise ValueError(f"{folder}: title is empty")
        if kind == "posts":
            entry["day"] = date.fromisoformat(entry["date"])
            if entry["day"].isoformat() != entry["date"]:
                raise ValueError(f"{folder}: use YYYY-MM-DD for date")
            entry.setdefault("published_at", f'{entry["date"]}T00:00:00+00:00')
            if datetime.fromisoformat(entry["published_at"]).utcoffset() is None:
                raise ValueError(f"{folder}: published_at requires a time zone")
        if "source_url" in entry and "redirect_to" in entry:
            raise ValueError(f"{folder}: choose a source link or a redirect")
        for field in ("source_url", "redirect_to"):
            if field in entry:
                url = urlsplit(entry[field])
                if url.scheme not in ("http", "https") or not url.hostname:
                    raise ValueError(f"{folder}: {field} must be an HTTP(S) URL")
        yield entry, body


def output_path(path):
    if not re.fullmatch(r"/(?:[A-Za-z0-9_.-]+/)*(?:[A-Za-z0-9_.-]+\.html)?", path):
        raise ValueError(f"Invalid public path: {path}")
    if any(part in (".", "..") for part in path.split("/")):
        raise ValueError(f"Invalid public path: {path}")
    relative = path.lstrip("/")
    return relative + "index.html" if path.endswith("/") else relative


def write_file(root, path, content):
    target = root / path
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("x", encoding="utf-8", newline="\n") as stream:
        stream.write(content)


def summary(html, limit=120):
    text = re.sub(r"(?is)<(script|style|pre)\b.*?</\1>", " ", html)
    text = " ".join(unescape(re.sub(r"<[^>]+>", " ", text)).split())
    return text if len(text) <= limit else text[:limit].rstrip() + "…"


def layout(title, path, content, description=None, og_type="website", language=None):
    site_title = SITE["title"]
    page_title = site_title if path == "/" else f"{title} | {site_title}"
    return render(
        "layout", content=content, language=escape(language or SITE["language"]),
        description=escape(description or SITE["description"]), og_type=og_type,
        site_title=escape(site_title), title=escape(title), page_title=escape(page_title),
        canonical=escape(SITE["origin"] + quote(path)), email=escape(SITE["email"]),
        author=escape(SITE["author"]),
    )


def display_date(day):
    return f"{MONTHS[day.month - 1]} {day.day}, {day.year}"


def external_badge(entry):
    if "redirect_to" not in entry:
        return ""
    host = urlsplit(entry["redirect_to"]).hostname
    label = "Qiita" if host == "qiita.com" else "External"
    return f'<span class="post-external">{label} &#8599;</span>'


def article_list(posts):
    years = []
    for entry, _ in posts:
        if not years or years[-1][0] != entry["day"].year:
            years.append((entry["day"].year, []))
        years[-1][1].append(render(
            "article-link", title=escape(entry["title"]), path=escape(quote(entry["path"])),
            iso=entry["day"].isoformat(), month=MONTHS[entry["day"].month - 1],
            day=entry["day"].day, badge=external_badge(entry),
        ))
    return "".join(render("year", year=year, articles="".join(items)) for year, items in years)


def article(entry, body):
    source_link = ""
    if "source_url" in entry:
        source_link = f'<p><a href="{escape(entry["source_url"])}">元記事を読む</a></p>'
    author = f' • {escape(entry["author"])}' if entry.get("author") else ""
    return render(
        "article", title=escape(entry["title"]), author=author, body=body,
        display_date=display_date(entry["day"]), published_at=escape(entry["published_at"]),
        source_link=source_link,
    )


def write_feed(root, posts):
    base = SITE["origin"]
    ET.register_namespace("", ATOM)
    feed = ET.Element(f"{{{ATOM}}}feed")

    def add(parent, name, value=None, **attributes):
        element = ET.SubElement(parent, f"{{{ATOM}}}{name}", attributes)
        element.text = value
        return element

    add(feed, "title", SITE["title"])
    add(feed, "id", base + "/feed.xml")
    add(feed, "link", href=base + "/feed.xml", rel="self")
    add(feed, "link", href=base + "/")
    updated = max((entry["published_at"] for entry, _ in posts),
                  key=datetime.fromisoformat, default="1970-01-01T00:00:00+00:00")
    add(feed, "updated", updated)
    add(add(feed, "author"), "name", SITE["author"])
    for entry, body in posts[:10]:
        url = base + quote(entry["path"])
        item = add(feed, "entry")
        add(item, "title", entry["title"])
        # Keep the existing Atom IDs stable for feed readers.
        add(item, "id", url.removesuffix(".html"))
        add(item, "link", href=url)
        add(item, "published", entry["published_at"])
        add(item, "updated", entry["published_at"])
        if entry.get("author"):
            add(add(item, "author"), "name", entry["author"])
        source = entry.get("source_url") or entry.get("redirect_to")
        if source:
            body += f'<p><a href="{escape(source)}">元記事を読む</a></p>'
        content = add(item, "content", body, type="html")
        content.set("{http://www.w3.org/XML/1998/namespace}base", url)
    write_file(root, "feed.xml", ET.tostring(feed, encoding="unicode", xml_declaration=True) + "\n")


def build(destination):
    shutil.copytree(ROOT / "static", destination, dirs_exist_ok=True)
    posts = sorted(
        entries("posts"),
        key=lambda post: (post[0]["day"], datetime.fromisoformat(post[0]["published_at"]), post[0]["path"]),
        reverse=True,
    )
    for entry, body in [*posts, *entries("pages")]:
        if "redirect_to" in entry:
            page = render(
                "redirect", page_title=escape(f'{entry["title"]} - {SITE["title"]}'),
                target=escape(entry["redirect_to"]),
            )
        else:
            if "day" in entry:
                page = layout(
                    entry["title"], entry["path"], article(entry, body),
                    description=entry.get("description") or summary(body),
                    og_type="article", language=entry.get("language"),
                )
            else:
                page = layout(entry["title"], entry["path"], body, language=entry.get("language"))
        write_file(destination, output_path(entry["path"]), page)

    home = render("index", years=article_list(posts))
    write_file(destination, "index.html", layout(SITE["title"], "/", home))
    write_feed(destination, posts)


if __name__ == "__main__":
    with TemporaryDirectory(prefix="site-", dir=ROOT) as temporary:
        destination = Path(temporary) / "public"
        build(destination)
        if PUBLIC.exists():
            shutil.rmtree(PUBLIC)
        destination.rename(PUBLIC)
