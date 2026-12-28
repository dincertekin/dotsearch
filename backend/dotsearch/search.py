from dotsearch.store import PageStore
from dotsearch.text import WORD, fold, query_terms

PAGE_SIZE = 10
SCAN_LENGTH = 200_000  # characters of a page searched for a snippet
FRAGMENTS = 2
BEFORE, AFTER = 40, 110  # characters shown around a match


def search(store: PageStore, words: list[str], page: int = 1) -> dict:
    """Find pages with all words, or with any of them if none has all."""
    if not words:
        return result_page(0, page, [])

    # Also match the last word as a prefix; that needs at least 2 characters.
    prefix = fold(words[-1]) if len(fold(words[-1])) >= 2 else None
    groups = [query_terms(word) for word in words]
    queries = ['|'.join(sorted(group)) for group in groups]
    if prefix:
        queries[-1] += f'|{prefix}*'

    total, rows = run_query(store, ' '.join(f'({query})' for query in queries), page)
    if total == 0 and len(words) > 1:
        total, rows = run_query(store, '|'.join(queries), page)

    wanted = set().union(*groups)
    results = []
    for url, title, description, content in rows:
        snippet = make_snippet(content, wanted, prefix)
        if not any(part['match'] for part in snippet) and description:
            snippet = [{'text': description, 'match': False}]
        results.append({'url': url, 'title': title, 'snippet': snippet})
    return result_page(total, page, results)


def result_page(total: int, page: int, results: list[dict]) -> dict:
    return {'total': total, 'page': page, 'page_size': PAGE_SIZE, 'results': results}


def run_query(store: PageStore, query: str, page: int) -> tuple[int, list[tuple]]:
    total, *rows = store.client.execute_command(
        'FT.SEARCH', store.index, query,
        'RETURN', '3', 'title', 'description', 'content',
        'SCORER', 'BM25STD',
        'LIMIT', str((page - 1) * PAGE_SIZE), str(PAGE_SIZE),
        'DIALECT', '2',
    )
    pages = []
    for key, values in zip(rows[::2], rows[1::2]):
        fields = dict(zip(values[::2], values[1::2]))
        pages.append((
            key.removeprefix(store.prefix),
            fields.get('title', ''), fields.get('description', ''), fields.get('content', ''),
        ))
    return total, pages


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
