import ipaddress
import socket
import time
from urllib.parse import urljoin, urlsplit

import requests
from bs4.exceptions import ParserRejectedMarkup
from protego import Protego

from dotsearch.frontier import Frontier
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
    """Crawls breadth-first from the seed URLs and saves pages to the store.

    A crawl that was stopped, or reached its page limit, continues where it was.
    """

    def __init__(self, store: PageStore, seeds: list[str], max_pages: int = 50,
                 delay: float = 1.0, external: bool = False, restart: bool = False):
        self.store = store
        self.max_pages = max_pages
        self.delay = delay
        self.external = external
        self.seeds = set(seeds)
        self.frontier = Frontier(store.client, store.name, seeds, external)
        if restart:
            self.frontier.clear()
        self.resumed = len(self.frontier) > 0
        if not self.resumed:
            self.frontier.clear()
            self.frontier.add_sites({site_of(url) for url in seeds})
            self.frontier.add(seeds)
        self.sites = self.frontier.sites()
        self.robots: dict[str, Protego] = {}
        self.session = requests.Session()
        self.session.headers['User-Agent'] = USER_AGENT

    def run(self) -> int:
        """Crawl until the page limit or the end of the queue. Returns pages saved."""
        saved = 0
        while saved < self.max_pages and (url := self.frontier.current()):
            if site_of(url) not in self.sites and not is_public(url):
                self.frontier.done()
                continue

            robots = self.robots_for(url)
            if not robots.can_fetch(url, USER_AGENT):
                print(f'  skipped (robots.txt): {url}')
                self.frontier.done()
                continue

            try:
                if self.visit(url):
                    saved += 1
                    print(f'[{saved}/{self.max_pages}] {url}')
            except (requests.RequestException, ParserRejectedMarkup, ValueError) as error:
                print(f'  failed: {url} ({error})')

            self.frontier.done()
            if saved < self.max_pages and len(self.frontier):
                crawl_delay = min(robots.crawl_delay(USER_AGENT) or 0, MAX_CRAWL_DELAY)
                time.sleep(max(self.delay, crawl_delay))
        if not len(self.frontier):
            self.frontier.clear()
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
                        self.frontier.add_sites(self.sites)
                        self.seeds.add(target)
                    self.enqueue([target])
                    self.store.add_alias(url, target)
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
        nofollow = 'nofollow' in rules
        self.enqueue([] if nofollow else page.links)

        if 'noindex' in rules:
            self.store.delete(url)
            return False

        # Pages reachable at several URLs are saved once, under their main URL.
        is_new = True
        if page.canonical and page.canonical != url and site_of(page.canonical) == site_of(url):
            self.store.delete(url)
            self.store.add_alias(url, page.canonical)
            is_new = self.frontier.mark_seen(page.canonical)
            url = page.canonical

        self.store.save(url, page.title, page.description, page.content,
                        page.language, [] if nofollow else page.content_links, page.headings)
        return is_new

    def enqueue(self, urls: list[str]):
        self.frontier.add([url for url in urls if self.external or site_of(url) in self.sites])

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
