# Croovy

<p>
  <picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/dincertekin/dincertekin/main/assets/badges/python-313-dark.svg"><img src="https://raw.githubusercontent.com/dincertekin/dincertekin/main/assets/badges/python-313-light.svg" alt="Python 3.13+" height="28"></picture>
  <picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/dincertekin/dincertekin/main/assets/badges/vue-dark.svg"><img src="https://raw.githubusercontent.com/dincertekin/dincertekin/main/assets/badges/vue-light.svg" alt="Vue 3" height="28"></picture>
  <a href="LICENSE"><picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/dincertekin/dincertekin/main/assets/badges/mit-dark.svg"><img src="https://raw.githubusercontent.com/dincertekin/dincertekin/main/assets/badges/mit-light.svg" alt="MIT license" height="28"></picture></a>
</p>

**A search engine you run yourself.** Croovy crawls the sites you point it at,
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
git clone https://github.com/dincertekin/croovy.git
cd croovy
```

**1. Start Redis Stack.** The crawler stores pages on port `6379` and the
search index lives on port `6380`:

```bash
redis-stack-server --port 6379 --daemonize yes
redis-stack-server --port 6380 --daemonize yes
```

**2. Create the index and crawl some pages:**

```bash
cd database && poetry install && cd src
poetry run python main.py init-index
poetry run python main.py crawl --url https://example.com --max 50
```

**3. Start the API** on http://127.0.0.1:6000:

```bash
cd backend && poetry install && cd src
poetry run python app.py
```

**4. Start the search page:**

```bash
cd frontend && npm install && npm run dev
```

The backend reads `REDIS_HOST`, `REDIS_DATA_PORT`, `REDIS_SEARCH_PORT` and
`REDIS_INDEX_NAME` from the environment; the frontend reads
`VITE_API_BASE_URL` from `frontend/.env`.

> **Known issue:** the crawler (`database/src/crawler/queue.py`) and the index
> (`database/src/indexer/setup_index.py`) have their ports hard-coded to
> different Redis servers, so freshly crawled pages don't show up in search
> yet.

## Contributing

Issues and pull requests are welcome. For bigger changes, please open an
issue first.

## License

[MIT](LICENSE)
