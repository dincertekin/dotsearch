import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from dotsearch.crawler import Crawler, is_public


@pytest.fixture
def site():
    """A local website: fill `pages` with path -> html or (status, headers, body)."""
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            requested.append(self.path)
            page = pages.get(self.path, (404, {}, ''))
            status, headers, body = page if isinstance(page, tuple) else (200, {}, page)
            self.send_response(status)
            for name, value in ({'Content-Type': 'text/html; charset=utf-8'} | headers).items():
                self.send_header(name, value)
            self.end_headers()
            self.wfile.write(body.encode())

        def log_message(self, *args):
            pass

    pages, requested = {}, []
    server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
    threading.Thread(target=server.serve_forever, args=(0.01,), daemon=True).start()
    server.pages, server.requested = pages, requested
    server.url = f'http://127.0.0.1:{server.server_port}'
    yield server
    server.shutdown()
    server.server_close()


def crawl(store, site, **options):
    return Crawler(store, [site.url + '/'], delay=0, **options).run()


def saved_paths(store, site):
    prefix = store.prefix + site.url
    return {key.removeprefix(prefix) for key in store.client.scan_iter(store.prefix + '*')}


def test_follows_links_within_the_site(store, site):
    site.pages |= {
        '/': '<title>Home</title><a href="/a">a</a><a href="/item?id=1">1</a>'
             '<a href="/item?id=2">2</a><a href="http://other.invalid/">other</a>',
        '/a': '<a href="/">home</a><a href="/missing">gone</a>',
        '/item?id=1': 'one',
        '/item?id=2': 'two',
    }
    assert crawl(store, site) == 4
    assert saved_paths(store, site) == {'/', '/a', '/item?id=1', '/item?id=2'}


def test_stops_at_the_page_limit(store, site):
    site.pages |= {'/': '<a href="/a">a</a><a href="/b">b</a>', '/a': 'a', '/b': 'b'}
    assert crawl(store, site, max_pages=2) == 2
    assert saved_paths(store, site) == {'/', '/a'}


def test_obeys_robots_txt(store, site):
    site.pages |= {
        '/robots.txt': 'User-agent: *\nDisallow: /private\nDisallow: /*?sort=',
        '/': '<a href="/private/x">x</a><a href="/list?sort=1">l</a><a href="/ok">ok</a>',
        '/private/x': 'secret', '/list?sort=1': 'list', '/ok': 'ok',
    }
    crawl(store, site)
    assert saved_paths(store, site) == {'/', '/ok'}
    assert not {'/private/x', '/list?sort=1'} & set(site.requested)


def test_stays_away_when_robots_txt_is_broken(store, site):
    site.pages |= {'/robots.txt': (503, {}, ''), '/': 'home'}
    assert crawl(store, site) == 0
    assert '/' not in site.requested


def test_obeys_page_level_robots_rules(store, site):
    site.pages |= {
        '/': '<a href="/noindex">1</a><a href="/header">2</a><a href="/nofollow">3</a>',
        '/noindex': '<meta name="robots" content="noindex"><a href="/found">f</a>',
        '/header': (200, {'X-Robots-Tag': 'noindex'}, 'hidden'),
        '/nofollow': '<meta name="robots" content="nofollow"><a href="/unfollowed">u</a>',
        '/found': 'found', '/unfollowed': 'unfollowed',
    }
    crawl(store, site)
    assert saved_paths(store, site) == {'/', '/nofollow', '/found'}


def test_follows_redirects_and_skips_other_files(store, site):
    site.pages |= {
        '/': (301, {'Location': '/home'}, ''),
        '/home': '<a href="/file">file</a><a href="/loop">loop</a>',
        '/file': (200, {'Content-Type': 'application/pdf'}, 'pdf'),
        '/loop': (302, {'Location': '/loop'}, ''),
    }
    assert crawl(store, site) == 1
    assert saved_paths(store, site) == {'/home'}


def test_duplicate_urls_are_saved_once(store, site):
    page = '<link rel="canonical" href="/a"><title>A</title>'
    site.pages |= {'/': '<a href="/a?ref=1">1</a><a href="/a?ref=2">2</a>',
                   '/a?ref=1': page, '/a?ref=2': page}
    assert crawl(store, site) == 2
    assert saved_paths(store, site) == {'/', '/a'}


def test_crawling_again_updates_and_removes_pages(store, site):
    site.pages |= {'/': '<title>Old</title><a href="/a">a</a>', '/a': 'a'}
    crawl(store, site)
    site.pages['/'] = '<title>New</title><a href="/a">a</a>'
    del site.pages['/a']
    crawl(store, site)
    assert saved_paths(store, site) == {'/'}
    assert store.client.hget(f'{store.prefix}{site.url}/', 'title') == 'New'


def test_external_links_never_reach_the_local_network(store, site):
    other = site.url.replace('127.0.0.1', 'localhost')
    site.pages |= {'/': f'<a href="{other}/admin">admin</a>', '/admin': 'admin'}
    assert crawl(store, site, external=True) == 1
    assert '/admin' not in site.requested
    assert not is_public('http://192.168.1.1/')
    assert is_public('http://1.1.1.1/')


def test_external_option_follows_links_to_other_sites(store, site, monkeypatch):
    monkeypatch.setattr('dotsearch.crawler.is_public', lambda url: True)
    other = site.url.replace('127.0.0.1', 'localhost')
    site.pages |= {'/': f'<a href="{other}/there">there</a>', '/there': 'there'}
    assert crawl(store, site) == 1
    assert crawl(store, site, external=True) == 2
    assert store.client.exists(f'{store.prefix}{other}/there')


def test_continues_an_unfinished_crawl(store, site):
    site.pages |= {'/': '<a href="/a">a</a><a href="/b">b</a>', '/a': '<a href="/c">c</a>',
                   '/b': 'b', '/c': 'c'}
    assert crawl(store, site, max_pages=2) == 2
    site.requested.clear()
    assert crawl(store, site, max_pages=2) == 2
    assert saved_paths(store, site) == {'/', '/a', '/b', '/c'}
    assert '/' not in site.requested
    # It is complete now, so the next crawl starts over
    assert crawl(store, site) == 4


def test_a_page_is_retried_when_the_crawl_was_stopped_there(store, site, monkeypatch):
    site.pages |= {'/': '<a href="/a">a</a>', '/a': 'a'}

    def stop(*args):
        raise KeyboardInterrupt

    with monkeypatch.context() as patch:
        patch.setattr(store, 'save', stop)
        with pytest.raises(KeyboardInterrupt):
            crawl(store, site)
    assert crawl(store, site) == 2


def test_restart_forgets_an_unfinished_crawl(store, site):
    site.pages |= {'/': '<a href="/a">a</a>', '/a': 'a'}
    crawl(store, site, max_pages=1)
    assert crawl(store, site, restart=True) == 2


def test_links_and_aliases_are_kept_for_ranking(store, site):
    site.pages |= {'/': '<a href="/old">1</a><a href="http://other.invalid/">2</a>',
                   '/old': (301, {'Location': '/new'}, ''), '/new': 'new'}
    crawl(store, site)
    links = store.client.hget(f'{store.prefix}{site.url}/', 'links').split('\n')
    assert links == [f'{site.url}/old', 'http://other.invalid/']
    assert store.client.hgetall(store.aliases_key) == {f'{site.url}/old': f'{site.url}/new'}
