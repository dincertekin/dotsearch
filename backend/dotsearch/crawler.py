import ipaddress
import socket
import time
from collections import deque
from urllib.parse import urljoin, urlsplit

import requests
from bs4.exceptions import ParserRejectedMarkup
from protego import Protego

from dotsearch.parser import normalize_url, parse_page, parse_robots
from dotsearch.store import PageStore

USER_AGENT = 'DotsearchBot/2.0'
TIMEOUT = 10  # seconds without an answer
MAX_DOWNLOAD_TIME = 30  # seconds for one page
MAX_PAGE_SIZE = 5 * 1024 * 1024
MAX_CRAWL_DELAY = 30  # seconds


def site_of(url: str) -> str:
    """The host and port of a URL, treating www.example.com as example.com."""
    return urlsplit(url).netloc.removeprefix('www.')


def is_public(url: str) -> bool:
    """Whether a host is on the internet, not on this machine or its network."""
    try:
        addresses = socket.getaddrinfo(urlsplit(url).hostname, None)
    except (OSError, UnicodeError):
        return False
    return all(ipaddress.ip_address(a[4][0].split('%')[0]).is_global for a in addresses)


class Crawler:
    """Crawls breadth-first from the seed URLs and saves pages to the store."""

    def __init__(self, store: PageStore, seeds: list[str], max_pages: int = 50,
                 delay: float = 1.0, external: bool = False):
        self.store = store
        self.max_pages = max_pages
        self.delay = delay
        self.external = external
        self.sites = {site_of(url) for url in seeds}
        self.queue = deque(dict.fromkeys(seeds))
        self.seen = set(self.queue)
        self.seeds = set(self.queue)
        self.robots: dict[str, Protego] = {}
        self.session = requests.Session()
        self.session.headers['User-Agent'] = USER_AGENT

    def run(self) -> int:
        """Crawl until the page limit or the end of the queue. Returns pages saved."""
        saved = 0
        while self.queue and saved < self.max_pages:
            url = self.queue.popleft()
            if site_of(url) not in self.sites and not is_public(url):
                continue

            robots = self.robots_for(url)
            if not robots.can_fetch(url, USER_AGENT):
                print(f'  skipped (robots.txt): {url}')
                continue

            try:
                if self.visit(url):
                    saved += 1
                    print(f'[{saved}/{self.max_pages}] {url}')
            except (requests.RequestException, ParserRejectedMarkup, ValueError) as error:
                print(f'  failed: {url} ({error})')

            if self.queue and saved < self.max_pages:
                crawl_delay = min(robots.crawl_delay(USER_AGENT) or 0, MAX_CRAWL_DELAY)
                time.sleep(max(self.delay, crawl_delay))
        return saved

    def visit(self, url: str) -> bool:
        """Fetch one page and queue its links. Returns whether it was saved."""
        with self.session.get(url, timeout=TIMEOUT, stream=True, allow_redirects=False) as response:
            if response.is_redirect:
                target = normalize_url(response.headers['Location'], url)
                if target:
                    # A site may live elsewhere now, e.g. example.com -> example.org
                    if url in self.seeds:
                        self.sites.add(site_of(target))
                        self.seeds.add(target)
                    self.enqueue(target)
                self.store.delete(url)
                return False

            if response.status_code in (404, 410):
                self.store.delete(url)
            if response.status_code != 200:
                print(f'  skipped (HTTP {response.status_code}): {url}')
                return False
            if 'text/html' not in response.headers.get('Content-Type', '').lower():
                return False

            html = self.download(response)
            header_rules = parse_robots(response.headers.get('X-Robots-Tag', ''))
            # requests assumes ISO-8859-1 when the header names no charset
            has_charset = 'charset' in response.headers['Content-Type'].lower()
            page = parse_page(html, url, response.encoding if has_charset else None)

        rules = page.robots | header_rules
        if 'nofollow' not in rules:
            for link in page.links:
                self.enqueue(link)

        if 'noindex' in rules:
            self.store.delete(url)
            return False

        # Pages reachable at several URLs are saved once, under their main URL.
        if page.canonical and page.canonical != url and site_of(page.canonical) == site_of(url):
            self.store.delete(url)
            already_saved = page.canonical in self.seen
            self.seen.add(page.canonical)
            url = page.canonical
        else:
            already_saved = False

        self.store.save(url, page.title, page.description, page.content)
        return not already_saved

    def enqueue(self, url: str):
        if url not in self.seen and (self.external or site_of(url) in self.sites):
            self.seen.add(url)
            self.queue.append(url)

    def download(self, response: requests.Response) -> bytes:
        deadline = time.monotonic() + MAX_DOWNLOAD_TIME
        body = bytearray()
        for chunk in response.iter_content(64 * 1024):
            body += chunk
            if len(body) >= MAX_PAGE_SIZE:
                break
            if time.monotonic() > deadline:
                raise requests.Timeout('page took too long to download')
        return bytes(body[:MAX_PAGE_SIZE])

    def robots_for(self, url: str) -> Protego:
        origin = urljoin(url, '/')
        if origin not in self.robots:
            self.robots[origin] = Protego.parse(self.fetch_robots(origin))
        return self.robots[origin]

    def fetch_robots(self, origin: str) -> str:
        """No robots.txt means crawl freely; a broken server means stay away."""
        try:
            response = self.session.get(origin + 'robots.txt', timeout=TIMEOUT)
        except requests.RequestException:
            return 'User-agent: *\nDisallow: /'
        if response.status_code >= 500:
            return 'User-agent: *\nDisallow: /'
        return response.text if response.status_code == 200 else ''
