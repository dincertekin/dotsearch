import os

import redis


class PageStore:
    """Crawled pages, kept as Redis hashes with a RediSearch index over them."""

    def __init__(self, client: redis.Redis, name: str = 'dotsearch'):
        self.client = client
        self.index = name
        self.prefix = f'{name}:page:'

    def create_index(self):
        try:
            self.client.execute_command(
                'FT.CREATE', self.index, 'ON', 'HASH', 'PREFIX', '1', self.prefix,
                'SCHEMA',
                'title', 'TEXT', 'WEIGHT', '5',
                'description', 'TEXT', 'WEIGHT', '2',
                'content', 'TEXT',
            )
        except redis.ResponseError as error:
            if 'already exists' not in str(error):
                raise

    def save(self, url: str, title: str, description: str, content: str):
        self.client.hset(self.prefix + url, mapping={
            'title': title,
            'description': description,
            'content': content,
        })

    def delete(self, url: str):
        self.client.delete(self.prefix + url)


def connect() -> PageStore:
    """Open the store on the server set by REDIS_HOST and REDIS_PORT."""
    return PageStore(redis.Redis(
        host=os.getenv('REDIS_HOST', 'localhost'),
        port=int(os.getenv('REDIS_PORT', '6379')),
        decode_responses=True,
    ))
