# dotsearch

[![license: MIT](https://img.shields.io/badge/license-MIT-111827)](LICENSE)
![Python 3.13+](https://img.shields.io/badge/python-3.13%2B-111827?logo=python)
![Vue 3](https://img.shields.io/badge/Vue-3-111827?logo=vuedotjs)

**A search engine you run yourself.** dotsearch crawls the sites you point it at,
indexes them in Redis, and gives you a fast search page with no ads, no
accounts and no tracking.

## How it works

```
database/   crawler  ──►  pages stored as JSON in Redis  ──►  RediSearch full-text index
backend/    Flask API: POST /search queries the index (titles weigh 5× more than text)
frontend/   Vue + Tailwind search page that calls the API
```

## Run it

Requires Python 3.13+ with [Poetry](https://python-poetry.org), Node.js, and
[Redis Stack](https://redis.io/docs/latest/operate/oss_and_stack/install/install-stack/)
(Redis with the JSON and Search modules).

```bash
git clone https://github.com/dincertekin/dotsearch.git
cd dotsearch
```

**1. Start Redis Stack.** One server holds the crawled pages and the search
index:

```bash
redis-stack-server --daemonize yes
# or: docker run -d -p 6379:6379 redis/redis-stack-server
```

**2. Create the index and crawl some pages:**

```bash
cd database && poetry install && cd src
poetry run python main.py init-index
poetry run python main.py crawl --url https://example.com --max 50
```

**3. Start the API** on http://127.0.0.1:8000:

```bash
cd backend && poetry install && cd src
poetry run python app.py
```

**4. Start the search page:**

```bash
cd frontend && npm install && npm run dev
```

The crawler and the API connect to `localhost:6379` by default. Set
`REDIS_HOST`, `REDIS_PORT` and `REDIS_INDEX_NAME` to change that; the
frontend reads `VITE_API_BASE_URL` from `frontend/.env`.

The API only accepts connections from your own machine. Set `API_HOST=0.0.0.0`
to open it to your network, and `API_DEBUG=1` to turn on Flask's debug mode
while developing. Don't use both together: the debugger can run code.

## Tests

```bash
cd backend && poetry run pytest
```

The tests search a temporary index, so they need Redis Stack running and are
skipped without it.

## Contributing

Issues and pull requests are welcome. For bigger changes, please open an
issue first.

## License

[MIT](LICENSE)
