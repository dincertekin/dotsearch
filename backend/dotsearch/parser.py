import re
from dataclasses import dataclass, field
from urllib.parse import urljoin, urlsplit, urlunsplit

import requests
from bs4 import BeautifulSoup

from dotsearch.text import clean_text, detect_language

DEFAULT_PORTS = {'http': 80, 'https': 443}
# Not part of what a page is about, so not worth indexing.
IGNORED = (
    'script, style, noscript, template, svg, iframe, dialog, '
    'nav, footer, button, select, textarea, label, '
    '[role=navigation], [role=banner], [role=contentinfo], [role=search], [role=dialog]'
)
# A shorter <main> is probably filled in by JavaScript, so use the whole page.
MIN_MAIN_LENGTH = 200
MAX_HEADINGS = 200


@dataclass
class Page:
    title: str
    description: str
    content: str
    language: str
    canonical: str | None = None
    headings: list[str] = field(default_factory=list)
    links: list[str] = field(default_factory=list)
    # Links in the text itself. Menus link to every page, which says little about them.
    content_links: list[str] = field(default_factory=list)
    robots: set[str] = field(default_factory=set)


def normalize_url(url: str, base: str = '') -> str | None:
    """Return one consistent absolute URL, or None if it can't be crawled."""
    try:
        parts = urlsplit(urljoin(base, url.strip()))
        port = parts.port
    except ValueError:
        return None
    if parts.scheme not in DEFAULT_PORTS or not parts.hostname:
        return None

    host = f'[{parts.hostname}]' if ':' in parts.hostname else parts.hostname
    if port and port != DEFAULT_PORTS[parts.scheme]:
        host = f'{host}:{port}'
    url = urlunsplit((parts.scheme, host, parts.path or '/', parts.query, ''))
    try:
        # Encodes /ışık and çiçek.com the way they are sent
        return requests.Request('GET', url).prepare().url
    except requests.RequestException:
        return None


def parse_robots(value: str) -> set[str]:
    """Read a robots meta tag or X-Robots-Tag header."""
    rules = {rule.strip().lower() for rule in value.split(',')}
    return rules | {'noindex', 'nofollow'} if 'none' in rules else rules


def find_links(tag, base: str) -> list[str]:
    links = {}  # a dict keeps the order links appear in
    for anchor in tag.find_all('a', href=True):
        if 'nofollow' not in (anchor.get('rel') or []):
            link = normalize_url(anchor['href'], base)
            if link:
                links[link] = True
    return list(links)


def visible_text(tag) -> str:
    """The text of an element, without the gaps that inline tags leave: 'a link .'"""
    text = clean_text(tag.get_text(' '))
    text = re.sub(r' ([.,)\]])(?= |$)', r'\1', text)
    return re.sub(r'(?<= )([(\[]) ', r'\1', text)


def parse_page(html: str | bytes, url: str, encoding: str | None = None) -> Page:
    options = {'from_encoding': encoding} if isinstance(html, bytes) else {}
    soup = BeautifulSoup(html, 'html.parser', **options)

    meta = {}
    robots = set()
    for tag in soup.find_all('meta', content=True):
        name = (tag.get('name') or tag.get('property') or '').lower()
        if name == 'robots':
            robots |= parse_robots(tag['content'])
        else:
            meta.setdefault(name, clean_text(tag['content']))

    base_tag = soup.find('base', href=True)
    base = urljoin(url, base_tag['href']) if base_tag else url

    links = find_links(soup, base)

    canonical_tag = soup.find('link', rel='canonical', href=True)
    canonical = normalize_url(canonical_tag['href'], base) if canonical_tag else None

    heading = soup.find('h1')
    title = (
        (clean_text(soup.title.get_text()) if soup.title else '')
        or meta.get('og:title')
        or (clean_text(heading.get_text(' ')) if heading else '')
        or url
    )

    for tag in soup.select(IGNORED):
        tag.decompose()
    body = soup.body or soup
    content = visible_text(body)
    main = soup.select_one('main, [role=main]')
    if main:
        main_content = visible_text(main)
        if len(main_content) >= MIN_MAIN_LENGTH:
            body, content = main, main_content

    headings = [clean_text(tag.get_text(' ')) for tag in soup.find_all(['h1', 'h2', 'h3'], limit=MAX_HEADINGS)]

    declared = (soup.html.get('lang') or '') if soup.html else ''

    return Page(
        title=title,
        description=meta.get('description') or meta.get('og:description') or '',
        content=content,
        language=detect_language(declared, content),
        headings=[heading for heading in headings if heading],
        canonical=canonical,
        links=links,
        content_links=find_links(body, base),
        robots=robots,
    )
