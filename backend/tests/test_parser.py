import pytest

from dotsearch.parser import normalize_url, parse_page, parse_robots


@pytest.mark.parametrize('url, expected', [
    ('HTTPS://Example.com', 'https://example.com/'),
    ('https://example.com:443/a#part', 'https://example.com/a'),
    ('http://example.com:8080/a?id=1', 'http://example.com:8080/a?id=1'),
    ('/about', 'https://base.test/about'),
    ('?page=2', 'https://base.test/dir/?page=2'),
    ('mailto:a@example.com', None),
    ('javascript:void(0)', None),
    ('http://[broken', None),
    ('http://example.com:99999/', None),
])
def test_normalize_url(url, expected):
    assert normalize_url(url, 'https://base.test/dir/') == expected


def test_parse_page():
    page = parse_page('''
        <html><head>
          <title> Zebra
            facts </title>
          <meta name="Description" content="About “zebras”">
          <meta name="robots" content="NoArchive, nofollow">
          <link rel="canonical" href="/zebra">
          <script>var hidden = 1</script>
        </head><body>
          <nav><a href="/menu">Menu</a></nav>
          <p>A <b>zebra</b> has stripes.</p>
          <a href="/b">B</a> <a href="/b#x">B again</a>
          <a href="/ad" rel="nofollow">Ad</a>
        </body></html>''', 'https://site.test/z?ref=1')

    assert page.title == 'Zebra facts'
    assert page.description == 'About "zebras"'
    assert page.content == 'A zebra has stripes. B B again Ad'
    assert page.canonical == 'https://site.test/zebra'
    assert page.links == ['https://site.test/menu', 'https://site.test/b']
    assert page.robots == {'noarchive', 'nofollow'}


def test_title_falls_back_to_heading_then_url():
    assert parse_page('<h1>Hello</h1>', 'https://site.test/').title == 'Hello'
    assert parse_page('<p>Hi</p>', 'https://site.test/').title == 'https://site.test/'


def test_encoding_from_header():
    html = '<title>Dinçer ığüş</title>'.encode('iso-8859-9')
    assert parse_page(html, 'https://site.test/', 'iso-8859-9').title == 'Dinçer ığüş'


def test_robots_none_means_noindex_and_nofollow():
    assert {'noindex', 'nofollow'} <= parse_robots('none')
