import pytest

from dotsearch.api import create_app
from dotsearch.rank import pagerank, resolve, scale, update_ranks
from dotsearch.store import MIN_RANK

SITE = 'https://site.test'


def test_pagerank_of_a_known_graph():
    # 0 and 1 link to each other, 2 links to both, nobody links to 2
    ranks = pagerank([[1], [0], [0, 1]])
    assert ranks == pytest.approx([0.475, 0.475, 0.05], abs=1e-4)


def test_pagerank_adds_up_with_dead_ends():
    ranks = pagerank([[1, 2], [2], [], []])
    assert sum(ranks) == pytest.approx(1)
    assert ranks[2] > ranks[1] > ranks[0] == pytest.approx(ranks[3])


def test_scale():
    assert scale([]) == []
    assert scale([0.5, 0.5]) == [MIN_RANK, MIN_RANK]
    assert scale([0.01, 0.1, 1]) == pytest.approx([MIN_RANK, (MIN_RANK + 1) / 2, 1], abs=1e-3)


def test_resolve_survives_loops():
    assert resolve('a', {'a': 'b', 'b': 'c'}) == 'c'
    assert resolve('a', {'a': 'b', 'b': 'a'}) in {'a', 'b'}


@pytest.fixture
def pages(store, wait_for_index):
    """Four pages with the same text; most links lead to /popular."""
    def save(path, *links):
        store.save(f'{SITE}/{path}', 'Zebra', '', 'zebra stripes', 'en', [f'{SITE}/{link}' for link in links])

    save('a', 'old-popular', 'missing', 'a')
    save('b', 'popular', 'popular')
    save('c', 'popular', 'b')
    save('popular')
    store.add_alias(f'{SITE}/old-popular', f'{SITE}/popular')
    wait_for_index(store, 4)
    return store


def rank_of(store, path):
    return store.client.hget(f'{store.prefix}{SITE}/{path}', 'rank')


def test_linked_pages_come_first(pages):
    assert update_ranks(pages) == 4
    results = create_app(pages).test_client().get('/api/search?q=zebra').get_json()['results']
    assert [result['url'].removeprefix(SITE) for result in results][:2] == ['/popular', '/b']
    assert rank_of(pages, 'popular') == '1.0'
    assert rank_of(pages, 'a') == rank_of(pages, 'c') == str(MIN_RANK)


def test_better_matches_beat_popular_pages(pages, wait_for_index):
    pages.save(f'{SITE}/guide', 'Stripes', '', 'stripes, all about stripes')
    wait_for_index(pages, 5)
    update_ranks(pages)
    results = create_app(pages).test_client().get('/api/search?q=stripes').get_json()['results']
    assert results[0]['url'] == f'{SITE}/guide'


def test_rank_is_kept_when_a_page_is_crawled_again(pages):
    update_ranks(pages)
    pages.save(f'{SITE}/popular', 'Zebra', '', 'new text')
    assert rank_of(pages, 'popular') == '1.0'


def test_deleted_pages_do_not_come_back(pages):
    pages.delete(f'{SITE}/a')
    pages.save_ranks({f'{SITE}/a': 0.7})
    assert not pages.client.exists(f'{pages.prefix}{SITE}/a')


def test_no_pages(store):
    assert update_ranks(store) == 0


def test_links_survive_a_lost_index(pages):
    for index in pages.client.execute_command('FT._LIST'):
        if index.startswith(pages.name):
            pages.client.execute_command('FT.DROPINDEX', index)
    pages.create_index()
    update_ranks(pages)
    assert rank_of(pages, 'popular') == '1.0'
