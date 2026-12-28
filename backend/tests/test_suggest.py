import pytest

from dotsearch.api import create_app


@pytest.fixture
def suggest(store, wait_for_index):
    def save(number, title, *headings, language='en'):
        store.save(f'https://site.test/{number}', title, '', 'Only in the text', language, [], headings)

    save(1, '5. Data Structures - Python documentation', '5.1.3. List Comprehensions', 'More on Lists')
    save(2, 'Functional HOWTO | Python', 'List Comprehensions', 'The itertools module')
    save(3, 'İstanbul - Vikipedi', 'Işık kuleleri [değiştir]', 'x' * 61 + ' list', language='tr')
    wait_for_index(store, 3)
    client = create_app(store).test_client()
    return lambda query: client.get('/api/suggest', query_string={'q': query}).get_json()['suggestions']


@pytest.mark.parametrize('query, expected', [
    ('lis', ['List Comprehensions', 'More on Lists']),
    ('list c', ['List Comprehensions']),
    ('compre', ['List Comprehensions']),
    ('data', ['Data Structures']),
    ('more on l', ['More on Lists']),
    ('itertools mod', ['The itertools module']),
    ('more on', ['More on Lists']),
    ('ist', ['İstanbul']),
    ('isik', ['Işık kuleleri']),
    ('IŞI', ['Işık kuleleri']),
    ('İstanbul', []),
    ('text', []),
    ('l', []),
    ('', []),
    ('?* @(', []),
])
def test_suggestions(suggest, query, expected):
    assert sorted(suggest(query)) == sorted(expected)


def test_phrases_starting_with_the_query_come_first(suggest):
    assert suggest('lis')[0] == 'List Comprehensions'
