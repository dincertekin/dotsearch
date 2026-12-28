import os
import time
import uuid

import redis

from dotsearch.text import detect_language, index_terms

# Ranks go from here to 1 and multiply a page's search score, so links raise it
# by up to 11%. With more, popular pages push away pages that fit the search better.
MIN_RANK = 0.9
BATCH = 500

# Pages may be deleted while ranks are calculated; don't bring them back
SAVE_RANK = """
if redis.call('EXISTS', KEYS[1]) == 1 then redis.call('HSET', KEYS[1], 'rank', ARGV[1]) end
"""


class PageStore:
    """Crawled pages, kept as Redis hashes with a RediSearch index over them."""

    def __init__(self, client: redis.Redis, name: str = 'dotsearch'):
        self.client = client
        self.name = name
        # An alias of the current index. Use a new name when the indexed fields
        # change, and list the old one.
        self.index = f'{name}:v4'
        self.old_indexes = [name, f'{name}:v2', f'{name}:v3']
        self.prefix = f'{name}:page:'
        self.aliases_key = f'{name}:aliases'

    def create_index(self):
        """Make sure there is an index to search."""
        with self.index_lock():
            if not self.has_index():
                self.update_old_pages()
                self.replace_index()

    def rebuild_index(self):
        """Replace the index with a fresh one, while searches go on.

        RediSearch keeps counting old versions of a page that is saved again.
        That distorts how rare words are, and so the order of results.
        """
        with self.index_lock():
            self.replace_index()

    def index_lock(self):
        return self.client.lock(f'{self.name}:index-lock', timeout=600, sleep=0.01)

    def has_index(self) -> bool:
        try:
            self.client.execute_command('FT.INFO', self.index)
            return True
        except redis.ResponseError:
            return False

    def replace_index(self):
        new = f'{self.index}:{uuid.uuid4().hex[:8]}'
        # Words are already folded, stemmed and filtered; see dotsearch.text
        self.client.execute_command(
            'FT.CREATE', new, 'ON', 'HASH', 'PREFIX', '1', self.prefix,
            'SCORE', str(MIN_RANK), 'SCORE_FIELD', 'rank',
            'STOPWORDS', '0',
            'SCHEMA',
            'title_terms', 'TEXT', 'WEIGHT', '5', 'NOSTEM',
            'description_terms', 'TEXT', 'WEIGHT', '2', 'NOSTEM',
            'headings_terms', 'TEXT', 'WEIGHT', '2', 'NOSTEM',
            'content_terms', 'TEXT', 'NOSTEM',
        )
        while self.is_indexing(new):
            time.sleep(0.01)
        self.client.execute_command('FT.ALIASUPDATE', self.index, new)
        for index in self.client.execute_command('FT._LIST'):
            if index.startswith(f'{self.index}:') and index != new:
                self.client.execute_command('FT.DROPINDEX', index)

    def is_indexing(self, index: str) -> bool:
        info = self.client.execute_command('FT.INFO', index)
        return str(dict(zip(info[::2], info[1::2]))['indexing']) != '0'

    def update_old_pages(self):
        """Bring pages saved by an older version up to date."""
        old_indexes = set(self.old_indexes) & set(self.client.execute_command('FT._LIST'))
        if not old_indexes:
            return
        for key in self.client.scan_iter(self.prefix + '*'):
            # Older versions saved menu links too, so leave links out until the next crawl
            fields = ('title', 'description', 'content', 'headings')
            title, description, content, headings = (
                value or '' for value in self.client.hmget(key, *fields)
            )
            self.save(key.removeprefix(self.prefix), title, description, content,
                      detect_language('', content), headings=headings.splitlines())
        for index in old_indexes:
            self.client.execute_command('FT.DROPINDEX', index)

    def save(self, url: str, title: str, description: str, content: str,
             language: str = 'en', links: list[str] = (), headings: list[str] = ()):
        with self.client.pipeline(transaction=True) as pipe:
            pipe.hset(self.prefix + url, mapping={
                'title': title,
                'description': description,
                'content': content,
                'headings': '\n'.join(headings),
                'title_terms': index_terms(title, language),
                'description_terms': index_terms(description, language),
                'headings_terms': index_terms(' '.join(headings), language),
                'content_terms': index_terms(content, language),
                'links': '\n'.join(links),
            })
            pipe.hdel(self.aliases_key, url)
            pipe.execute()

    def delete(self, url: str):
        self.client.delete(self.prefix + url)

    def add_alias(self, url: str, target: str):
        """Remember that links to one URL really lead to another."""
        if url != target:
            self.client.hset(self.aliases_key, url, target)

    def aliases(self) -> dict[str, str]:
        return self.client.hgetall(self.aliases_key)

    def links(self) -> dict[str, list[str]]:
        """Every saved page with the URLs it links to."""
        keys = list(self.client.scan_iter(self.prefix + '*', count=1000))
        pages = {}
        for start in range(0, len(keys), BATCH):
            batch = keys[start:start + BATCH]
            with self.client.pipeline(transaction=False) as pipe:
                for key in batch:
                    pipe.hget(key, 'links')
                for key, links in zip(batch, pipe.execute()):
                    pages[key.removeprefix(self.prefix)] = (links or '').splitlines()
        return pages

    def save_ranks(self, ranks: dict[str, float]):
        urls = list(ranks)
        for start in range(0, len(urls), BATCH):
            batch = urls[start:start + BATCH]
            with self.client.pipeline(transaction=False) as pipe:
                for url in batch:
                    pipe.hget(self.prefix + url, 'rank')
                saved = pipe.execute()
            with self.client.pipeline(transaction=False) as pipe:
                for url, old in zip(batch, saved):
                    # Writing makes RediSearch index the page again, so skip what is up to date
                    if old != str(ranks[url]):
                        pipe.eval(SAVE_RANK, 1, self.prefix + url, ranks[url])
                pipe.execute()


def connect() -> PageStore:
    """Open the store on the server set by REDIS_HOST and REDIS_PORT."""
    return PageStore(redis.Redis(
        host=os.getenv('REDIS_HOST', 'localhost'),
        port=int(os.getenv('REDIS_PORT', '6379')),
        decode_responses=True,
    ))
