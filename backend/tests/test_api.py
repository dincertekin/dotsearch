import time

import pytest
import redis

from dotsearch.api import create_app
from dotsearch.search import make_snippet
from dotsearch.store import PageStore

SITE = 'https://site.test'


@pytest.fixture
def get(store, wait_for_index):
    store.save(f'{SITE}/zebra', 'Zebra facts', 'About zebras',
               'A zebra has stripes. Vitamin C keeps it healthy. They were running.')
    store.save(f'{SITE}/python', 'Python eval explained', 'Code <b>tips</b>',
               'javascript: basics and the user-agent header, e.g. "quoted" text')
    wait_for_index(store, 2)
    client = create_app(store).test_client()
    return lambda **params: client.get('/api/search', query_string=params)


def urls(response):
    assert response.status_code == 200, response.get_json()
    return [result['url'].removeprefix(SITE) for result in response.get_json()['results']]


def test_result_format(get):
    assert get(q='stripes').get_json() == {
        'total': 1, 'page': 1, 'page_size': 10,
        'results': [{
            'url': f'{SITE}/zebra',
            'title': 'Zebra facts',
            'snippet': [
                {'text': 'A zebra has ', 'match': False},
                {'text': 'stripes', 'match': True},
                {'text': '. Vitamin C keeps it healthy. They were running.', 'match': False},
            ],
        }],
    }


def test_description_is_shown_when_only_the_title_matches(get):
    result = get(q='explained').get_json()['results'][0]
    assert result['snippet'] == [{'text': 'Code <b>tips</b>', 'match': False}]


@pytest.mark.parametrize('query, expected', [
    ('zebra?', ['/zebra']),
    ('“zebra”', ['/zebra']),
    ('ZEB', ['/zebra']),
    ('runs', ['/zebra']),
    ('vitamin c', ['/zebra']),
    ('user-agent', ['/python']),
    ('python eval', ['/python']),
    ('javascript: basics', ['/python']),
    ('what makes a zebra special?', ['/zebra']),
    ('is a', []),
    ('nothinghere', []),
    ('@title:{qx} | (qy) => [qz] %qa% $qb \\ ~ -"', []),
    ('\x00\x02 qqq', []),
])
def test_queries(get, query, expected):
    assert urls(get(q=query)) == expected


def test_pages(store, wait_for_index):
    for number in range(15):
        store.save(f'{SITE}/{number}', f'Lion {number}', '', 'lion')
    wait_for_index(store, 15)
    client = create_app(store).test_client()

    first = client.get('/api/search?q=lion')
    second = client.get('/api/search?q=lion&page=2')
    assert first.get_json()['total'] == second.get_json()['total'] == 15
    assert (len(urls(first)), len(urls(second))) == (10, 5)
    assert len({*urls(first), *urls(second)}) == 15
    assert urls(client.get('/api/search?q=lion&page=3')) == []


@pytest.mark.parametrize('params', [
    {}, {'q': ' '}, {'q': '???'}, {'q': 'z' * 201}, {'q': 'zebra', 'page': 0}, {'q': 'zebra', 'page': 1001},
])
def test_invalid_searches(get, params):
    response = get(**params)
    assert response.status_code == 400
    assert response.get_json()['error']


def test_redis_being_down():
    store = PageStore(redis.Redis(port=1))
    response = create_app(store).test_client().get('/api/search?q=zebra')
    assert response.status_code == 503
    assert response.get_json()['error']


@pytest.mark.parametrize('query', [
    'ışık', 'IŞIK', 'Işık', 'isik', 'ışıklar', 'ışıkları', 'istanbul', 'İSTANBUL', "İstanbul'da",
    'kitap', 'kitaplarımızdan', 'KİTAPLAR', 'güzel', 'guzel', 'güz', 'ışık ve gölge',
])
def test_turkish(store, wait_for_index, query):
    store.save(f'{SITE}/tr', 'Işıklar', '', 'İstanbul güzel. Kitabı okudum, gölge.', 'tr')
    wait_for_index(store, 1)
    client = create_app(store).test_client()
    assert urls(client.get('/api/search', query_string={'q': query})) == ['/tr']


def test_snippet_shows_text_around_matches():
    content = 'start ' * 50 + 'Kitapları okudum. ' + 'middle ' * 50 + 'bir kitap daha ' + 'end ' * 50
    snippet = make_snippet(content, {'kitap', 'kitap_tr'}, None)
    assert [part['text'] for part in snippet if part['match']] == ['Kitapları', 'kitap']
    text = ''.join(part['text'] for part in snippet)
    assert text.startswith('… start') and text.endswith(' …')
    assert len(text) < 320


@pytest.mark.parametrize('version', ['', ':v2'])
def test_pages_from_older_versions_stay_searchable(store, version):
    client = store.client
    client.execute_command('FT.DROPINDEX', store.index)
    old_index = store.name + version
    client.execute_command('FT.CREATE', old_index, 'ON', 'HASH', 'PREFIX', '1', store.prefix,
                           'SCHEMA', 'title', 'TEXT')
    client.hset(f'{store.prefix}{SITE}/old', mapping={
        'title': 'Zebras', 'description': '', 'content': 'stripes', 'links': 'https://a.test/\nhttps://b.test/'})
    store.create_index()
    app = create_app(store).test_client()
    for _ in range(100):  # existing pages are indexed in the background
        if app.get('/api/search?q=zebra').get_json()['total']:
            break
        time.sleep(0.02)
    assert urls(app.get('/api/search?q=zebra')) == ['/old']
    assert old_index not in client.execute_command('FT._LIST')
    assert client.hget(f'{store.prefix}{SITE}/old', 'links') == 'https://a.test/\nhttps://b.test/'


def test_index_can_be_created_by_two_processes_at_once(store, monkeypatch):
    execute = store.client.execute_command

    def no_index_yet(*args, **options):
        if args[0] == 'FT.INFO':
            raise redis.ResponseError('Unknown index name')
        return execute(*args, **options)

    monkeypatch.setattr(store.client, 'execute_command', no_index_yet)
    store.create_index()
