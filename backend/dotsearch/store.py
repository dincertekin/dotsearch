import os

import redis

from dotsearch.text import detect_language, index_terms


class PageStore:
    """Crawled pages, kept as Redis hashes with a RediSearch index over them."""

    def __init__(self, client: redis.Redis, name: str = 'dotsearch'):
        self.client = client
        self.name = name
        # Raise the version when the indexed fields change
        self.index = f'{name}:v2'
        self.prefix = f'{name}:page:'
        self.aliases_key = f'{name}:aliases'

    def create_index(self):
        try:
            self.client.execute_command('FT.INFO', self.index)
            return
        except redis.ResponseError:
            pass  # there is no index yet

        self.update_old_pages()
        # Words are already folded, stemmed and filtered; see dotsearch.text
        try:
            self.client.execute_command(
                'FT.CREATE', self.index, 'ON', 'HASH', 'PREFIX', '1', self.prefix,
                'STOPWORDS', '0',
                'SCHEMA',
                'title_terms', 'TEXT', 'WEIGHT', '5', 'NOSTEM',
                'description_terms', 'TEXT', 'WEIGHT', '2', 'NOSTEM',
                'content_terms', 'TEXT', 'NOSTEM',
            )
        except redis.ResponseError as error:
            # Another process, such as the server, may have just created it
            if 'already exists' not in str(error):
                raise

    def update_old_pages(self):
        """Bring pages saved by version 1 up to date."""
        for key in self.client.scan_iter(self.prefix + '*'):
            title, description, content = self.client.hmget(key, 'title', 'description', 'content')
            language = detect_language('', content or '')
            self.save(key.removeprefix(self.prefix), title or '', description or '', content or '', language)
        try:
            self.client.execute_command('FT.DROPINDEX', self.name)
        except redis.ResponseError:
            pass  # there was no version 1 index

    def save(self, url: str, title: str, description: str, content: str,
             language: str = 'en', links: list[str] = ()):
        with self.client.pipeline(transaction=True) as pipe:
            pipe.hset(self.prefix + url, mapping={
                'title': title,
                'description': description,
                'content': content,
                'title_terms': index_terms(title, language),
                'description_terms': index_terms(description, language),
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


def connect() -> PageStore:
    """Open the store on the server set by REDIS_HOST and REDIS_PORT."""
    return PageStore(redis.Redis(
        host=os.getenv('REDIS_HOST', 'localhost'),
        port=int(os.getenv('REDIS_PORT', '6379')),
        decode_responses=True,
    ))
