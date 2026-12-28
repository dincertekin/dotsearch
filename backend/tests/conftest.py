import time
import uuid

import pytest
import redis

from dotsearch.store import PageStore, connect


@pytest.fixture
def store():
    """An empty store under a unique name, removed after the test."""
    client = connect().client
    try:
        client.ping()
    except redis.ConnectionError:
        pytest.skip('Redis Stack is not running')

    store = PageStore(client, f'dotsearch-test-{uuid.uuid4().hex}')
    store.create_index()
    yield store
    for index in client.execute_command('FT._LIST'):
        if index.startswith(store.name):
            client.execute_command('FT.DROPINDEX', index)
    client.delete(*client.scan_iter(f'{store.name}:*'), store.aliases_key)


@pytest.fixture
def wait_for_index():
    """RediSearch indexes hashes as they are written, but be safe on slow machines."""
    def wait(store, count):
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline:
            if store.client.execute_command('FT.SEARCH', store.index, '*')[0] == count:
                return
            time.sleep(0.02)
        pytest.fail(f'{count} pages were not indexed in time')
    return wait
