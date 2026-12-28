import pytest

from dotsearch.parser import normalize_url, parse_page, parse_robots


@pytest.mark.parametrize('url, expected', [
    ('HTTPS://Example.com', 'https://example.com/'),
    ('https://example.com:443/a#part', 'https://example.com/a'),
    ('http://example.com:8080/a?id=1', 'http://example.com:8080/a?id=1'),
    ('/about', 'https://base.test/about'),
    ('?page=2', 'https://base.test/dir/?page=2'),
    ('/ışık?q=ş', 'https://base.test/%C4%B1%C5%9F%C4%B1k?q=%C5%9F'),
    ('/%C4%B1%C5%9F%C4%B1k', 'https://base.test/%C4%B1%C5%9F%C4%B1k'),
    ('https://çiçek.com', 'https://xn--iek-1lab.com/'),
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
    assert page.content_links == ['https://site.test/b']
    assert page.robots == {'noarchive', 'nofollow'}


def test_title_falls_back_to_heading_then_url():
    assert parse_page('<h1>Hello</h1>', 'https://site.test/').title == 'Hello'
    assert parse_page('<p>Hi</p>', 'https://site.test/').title == 'https://site.test/'


def test_encoding_from_header():
    html = '<title>Dinçer ığüş</title>'.encode('iso-8859-9')
    assert parse_page(html, 'https://site.test/', 'iso-8859-9').title == 'Dinçer ığüş'


def test_robots_none_means_noindex_and_nofollow():
    assert {'noindex', 'nofollow'} <= parse_robots('none')


def test_menus_and_controls_are_left_out():
    page = parse_page('''<body><div role="navigation">next | previous</div>
        <label>Theme <select><option>Auto</option></select></label><button>Copy</button>
        <h1>Title ¶</h1><p>Text</p></body>''', 'https://site.test/')
    assert page.content == 'Title Text'


def test_main_is_preferred_unless_it_is_nearly_empty():
    text = 'word ' * 50
    assert parse_page(f'<div>Ad</div><main>{text}</main>', 'https://site.test/').content == text.strip()
    assert parse_page('<div>Article</div><main>Loading</main>', 'https://site.test/').content == 'Article Loading'


@pytest.mark.parametrize('html, language', [
    ('<html lang="tr-TR"><p>Merhaba', 'tr'),
    ('<html lang="en"><p>Işık ve gölge üzerine yazılmış şiirler', 'tr'),
    ('<html lang="en-US"><p>Hello', 'en'),
    ('<html lang="de"><p>Hallo', ''),
    ('<p>Hello', 'en'),
])
def test_language(html, language):
    assert parse_page(html, 'https://site.test/').language == language


def test_headings_outside_menus():
    page = parse_page('<nav><h2>Menu</h2></nav><h1>One ¶</h1><h2></h2><h3>Two <i>three</i></h3><h4>Four</h4>',
                      'https://site.test/')
    assert page.headings == ['One', 'Two three']


def test_inline_tags_leave_no_gaps_before_punctuation():
    page = parse_page('<p>See <a>this</a>, (<i>or</i>) <a>that</a>. Use .env</p>', 'https://site.test/')
    assert page.content == 'See this, (or) that. Use .env'
