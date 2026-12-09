#!/usr/bin/env python3
"""Offline smoke check for the static brand doors.

Confirms local assets resolve, each door keeps its current primary link,
the quiet index stays noindex, and the Pages staging tree still ships
.nojekyll without CI or script files. No network and no third-party packages.
"""

from __future__ import annotations

import os
import subprocess
import sys
import threading
import urllib.request
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parent.parent

DOORS = {
    "alligator7": "https://www.youtube.com/channel/UCKOJdD9WkZSSrFBQMr-6TzQ",
    "tryharderthanks": "mailto:tryharderthanks@gmail.com",
    "mindfulwealthgroup": "https://www.instagram.com/mindfulwealthgroup/",
    "creativefaith": "https://www.instagram.com/creativefaithinnovations/",
}

HOME = "https://alligator7-hub.github.io/brand-doors/"

VOID_TAGS = {
    "area",
    "base",
    "br",
    "col",
    "embed",
    "hr",
    "img",
    "input",
    "link",
    "meta",
    "source",
    "track",
    "wbr",
}

# Split so this file does not contain the markers it searches for.
SECRET_MARKERS = (
    "BEGIN PRIVATE " + "KEY",
    "BEGIN RSA PRIVATE " + "KEY",
    "AKI" + "A",
    "gh" + "p_",
    "github_" + "pat_",
    "xox" + "b-",
    "xox" + "p-",
)

EXCLUDED_SCAN = {".git", "_site", "__pycache__"}


class PageParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.stack: list[str] = []
        self.errors: list[str] = []
        self.hrefs: list[tuple[str, str]] = []
        self.ctas: list[str] = []
        self.robots: list[str] = []
        self.saw_script = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self._record(tag, attrs)
        if tag not in VOID_TAGS:
            self.stack.append(tag)

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self._record(tag, attrs)

    def handle_endtag(self, tag: str) -> None:
        if tag in VOID_TAGS:
            return
        if not self.stack or self.stack[-1] != tag:
            self.errors.append(f"unexpected </{tag}>")
            return
        self.stack.pop()

    def close(self) -> None:
        super().close()
        if self.stack:
            self.errors.append("unclosed tags: " + ", ".join(self.stack))

    def _record(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attr = {key: value or "" for key, value in attrs}
        if tag == "script":
            self.saw_script = True
        if tag == "a":
            self.hrefs.append((tag, attr.get("href", "")))
            classes = attr.get("class", "").split()
            if "cta" in classes:
                self.ctas.append(attr.get("href", ""))
        if tag in {"link", "img", "script"} and attr.get("href"):
            self.hrefs.append((tag, attr["href"]))
        if tag in {"img", "script"} and attr.get("src"):
            self.hrefs.append((tag, attr["src"]))
        if tag == "meta" and attr.get("name", "").lower() == "robots":
            self.robots.append(attr.get("content", ""))


def fail(errors: list[str]) -> int:
    for error in errors:
        print(f"error: {error}", file=sys.stderr)
    return 1


def is_external(url: str) -> bool:
    if url.startswith(("#", "mailto:", "tel:")):
        return True
    parts = urlsplit(url)
    return parts.scheme in {"http", "https", "mailto", "tel"}


def local_target(page: Path, url: str) -> Path | None:
    if url.strip() == "":
        return None
    path = unquote(urlsplit(url).path)
    if path.startswith("/"):
        return None
    target = (page.parent / path).resolve()
    try:
        target.relative_to(ROOT)
    except ValueError:
        return None
    if target.is_dir():
        return target / "index.html"
    return target


def check_html(errors: list[str]) -> None:
    index = ROOT / "index.html"
    index_parser = parse_html(index, errors)
    index_hrefs = [href for tag, href in index_parser.hrefs if tag == "a"]
    expected_index = [f"{name}/" for name in DOORS]
    if index_hrefs != expected_index:
        errors.append(f"index links are {index_hrefs}, expected {expected_index}")
    if not any("noindex" in content for content in index_parser.robots):
        errors.append("quiet index is missing robots noindex")

    not_found = parse_html(ROOT / "404.html", errors)
    home_links = [href for tag, href in not_found.hrefs if tag == "a"]
    if home_links != [HOME]:
        errors.append(f"404 home link is {home_links}, expected {[HOME]}")

    for name, cta in DOORS.items():
        page = ROOT / name / "index.html"
        parser = parse_html(page, errors)
        if parser.ctas != [cta]:
            errors.append(f"{name} primary link is {parser.ctas}, expected {[cta]}")
        if any("noindex" in content for content in parser.robots):
            errors.append(f"{name} door is noindex")
        text = page.read_text(encoding="utf-8")
        if name == "mindfulwealthgroup" and "tiktok.com" in text.lower():
            errors.append("mindfulwealthgroup links TikTok; that link stays off the door")
        for asset in ("styles.css", "favicon.svg"):
            if not (page.parent / asset).is_file():
                errors.append(f"{name} is missing {asset}")
        linked = {href for _, href in parser.hrefs}
        if "styles.css" not in linked or "favicon.svg" not in linked:
            errors.append(f"{name} does not link its stylesheet and favicon")


def parse_html(path: Path, errors: list[str]) -> PageParser:
    parser = PageParser()
    try:
        parser.feed(path.read_text(encoding="utf-8"))
        parser.close()
    except Exception as exc:  # HTMLParser raises on some malformed input
        errors.append(f"{path.relative_to(ROOT)}: {exc}")
        return parser
    for problem in parser.errors:
        errors.append(f"{path.relative_to(ROOT)}: {problem}")
    if parser.saw_script:
        errors.append(f"{path.relative_to(ROOT)} contains a script tag")
    for tag, href in parser.hrefs:
        if href.strip() == "":
            errors.append(f"{path.relative_to(ROOT)} has an empty {tag} URL")
            continue
        if href.lower().startswith("javascript:"):
            errors.append(f"{path.relative_to(ROOT)} has a javascript URL")
            continue
        if is_external(href):
            continue
        target = local_target(path, href)
        if target is None or not target.is_file():
            errors.append(f"{path.relative_to(ROOT)} links missing {href}")
    return parser


def check_svgs(errors: list[str]) -> None:
    for path in sorted(ROOT.glob("*/*.svg")):
        try:
            ET.parse(path)
        except ET.ParseError as exc:
            errors.append(f"{path.relative_to(ROOT)}: {exc}")


def check_secrets(errors: list[str]) -> None:
    for path in sorted(ROOT.rglob("*")):
        if not path.is_file():
            continue
        if any(part in EXCLUDED_SCAN for part in path.relative_to(ROOT).parts):
            continue
        if path.suffix not in {".html", ".css", ".svg", ".yml", ".yaml", ".md", ".py"} and path.name != ".nojekyll":
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeError:
            errors.append(f"{path.relative_to(ROOT)} is not utf-8")
            continue
        for marker in SECRET_MARKERS:
            if marker in text:
                errors.append(f"{path.relative_to(ROOT)} contains a secret-like marker ({marker})")


def check_workflow(errors: list[str]) -> None:
    workflow = (ROOT / ".github" / "workflows" / "pages.yml").read_text(encoding="utf-8")
    required = [
        "actions/checkout@v7",
        "actions/configure-pages@v6",
        "actions/upload-pages-artifact@v5",
        "actions/deploy-pages@v5",
        "include-hidden-files: true",
        "python3 scripts/stage_site.py",
        "cancel-in-progress: false",
        "pages: write",
        "id-token: write",
    ]
    for needle in required:
        if needle not in workflow:
            errors.append(f"pages.yml is missing {needle}")


def check_stage(errors: list[str]) -> Path | None:
    completed = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "stage_site.py")],
        cwd=ROOT,
        text=True,
        capture_output=True,
        check=False,
    )
    if completed.returncode != 0:
        errors.append(completed.stderr.strip() or "stage_site.py failed")
        return None

    staged = ROOT / "_site"
    expected: set[Path] = set()
    for dirpath, dirnames, filenames in os.walk(ROOT):
        current = Path(dirpath)
        relative = current.relative_to(ROOT)
        dirnames[:] = [name for name in dirnames if name not in {".git", ".github", "_site", "scripts"}]
        if relative.parts and relative.parts[0] in {".git", ".github", "_site", "scripts"}:
            continue
        for name in filenames:
            if name == ".gitignore":
                continue
            expected.add(relative / name if relative.parts else Path(name))
    expected.add(Path(".nojekyll"))

    actual = {path.relative_to(staged) for path in staged.rglob("*") if path.is_file()}
    missing = expected - actual
    extra = actual - expected
    if missing:
        errors.append("staged site missing " + ", ".join(str(path) for path in sorted(missing)))
    if extra:
        errors.append("staged site has extra " + ", ".join(str(path) for path in sorted(extra)))
    for banned in (Path(".github"), Path("scripts"), Path(".git"), Path(".gitignore")):
        if (staged / banned).exists():
            errors.append(f"staged site includes {banned}")
    if not (staged / ".nojekyll").is_file():
        errors.append("staged site is missing .nojekyll")
    return staged


def check_http(staged: Path, errors: list[str]) -> None:
    class Handler(SimpleHTTPRequestHandler):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, directory=str(staged), **kwargs)

        def log_message(self, fmt: str, *args) -> None:
            return

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    host, port = server.server_address[:2]
    expected_body = {
        "/": b"Alligator7",
        "/alligator7/": b"Watch the next clip",
        "/tryharderthanks/": b"Come through",
        "/mindfulwealthgroup/": b"Follow @mindfulwealthgroup",
        "/creativefaith/": b"Follow the work",
        "/404.html": HOME.encode(),
        "/root.css": b"color-scheme",
        "/alligator7/styles.css": b"--acid",
        "/alligator7/favicon.svg": b"<svg",
        "/tryharderthanks/styles.css": b"--heat",
        "/tryharderthanks/favicon.svg": b"<svg",
        "/mindfulwealthgroup/styles.css": b"--sage",
        "/mindfulwealthgroup/favicon.svg": b"<svg",
        "/creativefaith/styles.css": b"--gold",
        "/creativefaith/favicon.svg": b"<svg",
    }
    try:
        for path, needle in expected_body.items():
            with urllib.request.urlopen(f"http://{host}:{port}{path}", timeout=5) as response:
                body = response.read()
                if response.status != 200 or needle not in body:
                    errors.append(f"{path} did not serve the expected page")
        with urllib.request.urlopen(
            f"http://{host}:{port}/mindfulwealthgroup/", timeout=5
        ) as response:
            if b"tiktok.com" in response.read().lower():
                errors.append("staged Mindful Wealth Group page links TikTok")
    except Exception as exc:
        errors.append(f"local serve failed: {exc}")
    finally:
        server.shutdown()


def main() -> int:
    errors: list[str] = []
    check_html(errors)
    check_svgs(errors)
    check_secrets(errors)
    check_workflow(errors)
    staged = check_stage(errors)
    if staged is not None:
        check_http(staged, errors)
    if errors:
        return fail(errors)
    print(f"ok: {len(DOORS) + 2} html pages, staging matches the doors, local serve passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
