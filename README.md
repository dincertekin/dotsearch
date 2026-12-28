<div align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/logo-dark.svg">
    <img src="docs/logo-light.svg" alt="dotsearch logo" width="280">
  </picture>
  <h1>dotsearch</h1>
  <p>A search engine you run yourself.</p>
</div>

<p align="center">
  <a href="https://github.com/dincertekin/dotsearch/actions/workflows/ci.yml"><img src="https://img.shields.io/github/actions/workflow/status/dincertekin/dotsearch/ci.yml?label=tests" alt="Tests"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-111827" alt="MIT license"></a>
  <img src="https://img.shields.io/badge/python-3.13%2B-111827?logo=python" alt="Python 3.13+">
  <img src="https://img.shields.io/badge/Vue-3-111827?logo=vuedotjs" alt="Vue 3">
</p>

<p align="center">
  <a href="#run-it">Run it</a> ·
  <a href="#crawling">Crawling</a> ·
  <a href="#how-it-works">How it works</a> ·
  <a href="#develop">Develop</a> ·
  <a href="#contributing">Contributing</a>
</p>

dotsearch crawls the sites you point it at, indexes them in Redis, and gives you
a fast search page with no ads, no accounts and no tracking.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/home-dark.png">
  <img src="docs/home-light.png" alt="The search page, suggesting searches while typing">
</picture>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/results-dark.png">
  <img src="docs/results-light.png" alt="Search results with matching words in bold">
</picture>

## Run it

You need [Docker](https://docs.docker.com/get-started/get-docker/).

```bash
git clone https://github.com/dincertekin/dotsearch.git
cd dotsearch
docker compose up -d --build
docker compose run --rm app dotsearch crawl https://docs.python.org/3/
```

Then open http://localhost:8000 and search.

## Crawling

```bash
dotsearch crawl https://example.com https://example.org --max 500
```

| Option | Meaning |
|---|---|
| `--max` | Pages to save (default 50) |
| `--delay` | Seconds between pages (default 1) |
| `--external` | Also follow links to other sites |
| `--restart` | Start over instead of continuing an unfinished crawl |

With Docker, put `docker compose run --rm app` in front.

The crawler stays on the sites you name, obeys `robots.txt` and `noindex`, and
only reads HTML, so pages built entirely by JavaScript come out empty.

A crawl that was stopped or reached `--max` continues when you run the same
command again. Once a site is finished, the next run refreshes its pages.

## How it works

```
backend/    dotsearch crawl   fetches pages and saves them in Redis
            dotsearch serve   answers GET /api/search?q=zebra&page=1
                              and GET /api/suggest?q=zeb
frontend/   Vue + Tailwind search page
```

Redis Stack keeps the pages and does the full-text search. Exact words count most,
and more so in the title.

After each crawl, pages are ranked by the links between them with
[PageRank](https://en.wikipedia.org/wiki/PageRank): a link from a page that is
linked a lot counts more. Links in menus and footers don't count. The rank raises
a page's score by up to 11%, so pages that fit the search better still come first.

Searches ignore accents and match other forms of a word in English and Turkish:
`isik` finds "Işıklar" and `kitap` finds "kitaplarımızdan". In other languages,
words match as they are written.

Suggestions come from the titles and headings of your own pages. What you type is
not stored or sent anywhere else.

## Develop

Requires Python 3.13+ with [Poetry](https://python-poetry.org), Node.js 24 and
Docker for Redis.

```bash
docker compose up -d redis

cd backend
poetry install
poetry run dotsearch crawl https://docs.python.org/3/
poetry run dotsearch serve

# in a second terminal
cd frontend
npm install
npm run dev
```

Run the tests with `poetry run pytest` in `backend/`. They need Redis running,
use a temporary index, and leave your pages alone. `REDIS_HOST` and `REDIS_PORT`
point dotsearch at another Redis server.

## Contributing

Issues and pull requests are welcome. For bigger changes, please open an
issue first.

## License

[MIT](LICENSE). The page uses the
[Atkinson Hyperlegible Next](https://www.brailleinstitute.org/freefont/) and
[Figtree](https://github.com/erikdkennedy/figtree) fonts (SIL Open Font License)
and [Lucide](https://lucide.dev) icons (ISC).
