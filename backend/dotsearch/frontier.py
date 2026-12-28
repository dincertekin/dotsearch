import hashlib

import redis


class Frontier:
    """The state of one crawl, kept in Redis so a stopped crawl can continue."""

    def __init__(self, client: redis.Redis, name: str, seeds: list[str], external: bool):
        self.client = client
        crawl = '\n'.join([*sorted(set(seeds)), str(external)])
        key = f'{name}:crawl:{hashlib.sha256(crawl.encode()).hexdigest()[:16]}'
        self.queue_key = f'{key}:queue'
        self.seen_key = f'{key}:seen'
        self.sites_key = f'{key}:sites'

    def __len__(self) -> int:
        return self.client.llen(self.queue_key)

    def current(self) -> str | None:
        """The next URL. It stays queued until done(), in case we are stopped."""
        return self.client.lindex(self.queue_key, 0)

    def done(self):
        self.client.lpop(self.queue_key)

    def add(self, urls: list[str]):
        """Queue the URLs that this crawl has not come across yet."""
        urls = list(dict.fromkeys(urls))
        if not urls:
            return
        seen = self.client.smismember(self.seen_key, urls)
        new = [url for url, known in zip(urls, seen) if not known]
        if new:
            with self.client.pipeline(transaction=True) as pipe:
                pipe.sadd(self.seen_key, *new)
                pipe.rpush(self.queue_key, *new)
                pipe.execute()

    def mark_seen(self, url: str) -> bool:
        """Returns whether the URL was new."""
        return bool(self.client.sadd(self.seen_key, url))

    def sites(self) -> set[str]:
        return self.client.smembers(self.sites_key)

    def add_sites(self, sites: set[str]):
        self.client.sadd(self.sites_key, *sites)

    def clear(self):
        self.client.delete(self.queue_key, self.seen_key, self.sites_key)
