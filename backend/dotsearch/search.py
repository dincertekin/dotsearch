from dotsearch.store import PageStore
from dotsearch.text import WORD, fold, query_terms

PAGE_SIZE = 10
SCAN_LENGTH = 200_000  # characters of a page searched for a snippet
FRAGMENTS = 2
# How much a match counts compared with the exact word
ROOT_WEIGHT = 0.2  # 'lists' for 'list'
PREFIX_WEIGHT = 0.1  # 'listing' for 'list'
TITLE_WEIGHT = 3  # added when the title has the word, on top of the text
BEFORE, AFTER = 40, 110  # characters shown around a match


def search(store: PageStore, words: list[str], page: int = 1) -> dict:
    """Find pages with all words, or with any of them if none has all.

    The order depends on how well the text matches and on the page's rank.
    """
    if not words:
        return result_page(0, page, [])

    # Also match the last word as a prefix; that needs at least 2 characters.
    prefix = fold(words[-1]) if len(fold(words[-1])) >= 2 else None
    queries = [word_query(word) for word in words[:-1]] + [word_query(words[-1], prefix)]

    total, rows = run_query(store, ' '.join(queries), page)
    if total == 0 and len(words) > 1:
        total, rows = run_query(store, '|'.join(queries), page)

    wanted = set().union(*map(query_terms, words))
    results = []
    for url, title, description, content in rows:
        snippet = make_snippet(content, wanted, prefix)
        if not any(part['match'] for part in snippet) and description:
            snippet = [{'text': description, 'match': False}]
        results.append({'url': url, 'title': title, 'snippet': snippet})
    return result_page(total, page, results)


def word_query(word: str, prefix: str | None = None) -> str:
    """Match one word, and count each way of matching by its weight.

    RediSearch is picky here: it ignores weights in optional (~) parts, spreads
    the weight of a nested group over its parent, and wants fields to come first.
    """
    exact = fold(word)
    roots = sorted(query_terms(word) - {exact})
    parts = [
        weighted(f'@title_terms:({exact})', TITLE_WEIGHT),
        *(weighted(f'@title_terms:({root})', TITLE_WEIGHT * ROOT_WEIGHT) for root in roots),
        f'({exact})',
        *(weighted(root, ROOT_WEIGHT) for root in roots),
    ]
    if prefix:
        parts.append(weighted(f'{prefix}*', PREFIX_WEIGHT))
    return f'({"|".join(parts)})'


def weighted(term: str, weight: float) -> str:
    return f'(({term})=>{{$weight:{weight:g}}})'


def result_page(total: int, page: int, results: list[dict]) -> dict:
    return {'total': total, 'page': page, 'page_size': PAGE_SIZE, 'results': results}


def run_query(store: PageStore, query: str, page: int) -> tuple[int, list[tuple]]:
    start = (page - 1) * PAGE_SIZE
    with store.client.pipeline(transaction=False) as pipe:
        # VERBATIM because words already come with their roots
        pipe.execute_command('FT.SEARCH', store.index, query, 'VERBATIM', 'LIMIT', '0', '0', 'DIALECT', '2')
        # FT.SEARCH may order equal scores differently for each page of results,
        # so results would repeat. Here equal scores are ordered by URL.
        pipe.execute_command(
            'FT.AGGREGATE', store.index, query, 'VERBATIM', 'SCORER', 'BM25STD', 'ADDSCORES',
            'LOAD', '1', '@__key',
            'SORTBY', '4', '@__score', 'DESC', '@__key', 'ASC', 'MAX', str(start + PAGE_SIZE),
            'LIMIT', str(start), str(PAGE_SIZE),
            'DIALECT', '2',
        )
        (total, *_), (_, *rows) = pipe.execute()

    keys = [dict(zip(row[::2], row[1::2]))['__key'] for row in rows]
    with store.client.pipeline(transaction=False) as pipe:
        for key in keys:
            pipe.hmget(key, 'title', 'description', 'content')
        pages = pipe.execute()
    return total, [
        (key.removeprefix(store.prefix), *(field or '' for field in fields))
        for key, fields in zip(keys, pages)
    ]


def make_snippet(content: str, wanted: set[str], prefix: str | None) -> list[dict]:
    """Text around the first matches, in parts so clients can highlight without HTML."""
    starts = {term[:2] for term in wanted}

    def matches(word: str) -> bool:
        folded = fold(word)
        # Finding a word's root is slow, so only do it for likely words
        return folded[:2] in starts and (
            bool(prefix and folded.startswith(prefix)) or not wanted.isdisjoint(query_terms(word))
        )

    text = content[:SCAN_LENGTH]
    parts = []
    end = 0
    for _ in range(FRAGMENTS):
        first = next((m for m in WORD.finditer(text, end) if matches(m.group())), None)
        if not first:
            break
        start = max(end, first.start() - BEFORE)
        if start > end:
            start = text.find(' ', start, first.start()) + 1 or first.start()
            parts.append({'text': '… ', 'match': False})
        end = first.start() + AFTER
        end = len(text) if end >= len(text) else max(text.rfind(' ', first.end(), end), first.end())

        position = start
        for match in WORD.finditer(text, start, end):
            if matches(match.group()):
                parts.append({'text': text[position:match.start()], 'match': False})
                parts.append({'text': match.group(), 'match': True})
                position = match.end()
        parts.append({'text': text[position:end], 'match': False})

    if not parts:
        end = 200
        parts.append({'text': text[:end], 'match': False})
    if end < len(content):
        parts.append({'text': ' …', 'match': False})
    return [part for part in parts if part['text']]
