# AGENTS.md

dotsearch is a self-hosted search engine: a Python crawler and API (`backend/`),
a Vue search page (`frontend/`), and Redis Stack for storage and full-text search.
See [README.md](README.md) for what it does and how to run it.

## Commands

Run everything: `docker compose up -d --build`, then open http://localhost:8000.

Backend, in `backend/` (Python 3.13, Poetry, Redis on `localhost:6379`):

```bash
poetry install
poetry run pytest
poetry run dotsearch crawl https://example.com --max 10
poetry run dotsearch serve
```

Without Python or Poetry installed, run the tests from the repository root:

```bash
docker compose up -d redis
docker run --rm --network container:$(docker compose ps -q redis) -v "$PWD/backend:/src:ro" python:3.13-slim \
  sh -c "cp -r /src /app && cd /app && pip install -q poetry && poetry install -q && poetry run pytest"
```

Tests are **skipped, not failed**, when Redis is not reachable, so check the
summary. They use temporary names and leave saved pages alone.

Frontend, in `frontend/` (Node.js 24): `npm ci`, `npm run dev`, `npm run build`.
There are no frontend tests, so check changes in a browser: light and dark mode,
and a 360px wide screen.

CI runs the backend tests and the frontend build.

## Where things are

| File in `backend/dotsearch/` | Does |
|---|---|
| `crawler.py`, `frontier.py` | Fetches pages; the queue in Redis that lets a crawl continue |
| `parser.py` | Turns HTML into text, headings and links |
| `text.py` | Folds accents, finds word roots, removes stopwords |
| `store.py` | Redis keys, the index, and upgrades of older data |
| `rank.py` | PageRank, run after each crawl |
| `search.py`, `suggest.py` | Queries, snippets and suggestions |
| `api.py`, `cli.py` | `/api/search` and `/api/suggest`; the `dotsearch` command |

In `frontend/src/`, `useSearch.js` keeps the search in the address bar and
`useSuggestions.js` loads suggestions.

## Rules

- **Crawl politely.** Keep obeying `robots.txt`, `noindex`, `nofollow` and the delay.
  With `--external`, never fetch addresses on the local network.
- **Keep searches private.** Don't store what people type, and don't load fonts,
  scripts or anything else from other servers.
- **Turkish must work.** Pages and searches must go through the same functions in
  `text.py`. RediSearch and plain `lower()` get `ı` and `İ` wrong.
- **Page text is untrusted.** The API returns snippets as parts, not HTML. Don't use
  `v-html`.
- **Keep it readable.** Atkinson Hyperlegible Next, 16px for body text and never below
  14px, strong contrast, and everything usable with the keyboard.
- **Don't draw icons.** Use Lucide (`@lucide/vue`).

## Before changing search

- When indexed fields change, give `PageStore.index` a new version and add the old one
  to `old_indexes`, so existing pages are upgraded.
- `PageStore.index` is an alias. Saving a page again leaves old counts in RediSearch
  and distorts scores, so crawls end with `rebuild_index()`.
- RediSearch ignores weights in optional (`~`) parts and spreads the weight of a nested
  group over its parent. Build queries with `word_query()`, and check scores with
  `FT.SEARCH … WITHSCORES EXPLAINSCORE`.
- Weights were tuned on real crawled pages. Compare results before and after changing them.

## Commits

Use [Conventional Commits](https://www.conventionalcommits.org), such as
`fix(crawler): …`. Don't add AI tools as co-authors or mention them. Commit straight
to `main`; there are no pull requests. Push only when asked.
