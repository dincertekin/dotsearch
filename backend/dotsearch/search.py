import re

from dotsearch.store import PageStore
from dotsearch.text import clean_text

PAGE_SIZE = 10
# Same characters RediSearch splits words on when indexing, plus backslash.
SEPARATORS = re.compile(r'[\s,./(){}\[\]:;~!@#$%^&*\-=+|\'`"<>?\\]+')
# Mark matches with control characters, which clean_text keeps out of pages.
MATCH_START, MATCH_END = '\x02', '\x03'


def split_words(text: str) -> list[str]:
    return SEPARATORS.sub(' ', clean_text(text)).split()


def search(store: PageStore, words: list[str], page: int = 1) -> dict:
    """Find pages with all words, or with any of them if none has all."""
    # Also match the last word as a prefix; that needs at least 2 characters.
    *rest, last = words
    terms = [*rest, f'({last}|{last}*)' if len(last) >= 2 else last]

    total, results = run_query(store, ' '.join(terms), page)
    if total == 0 and len(terms) > 1:
        total, results = run_query(store, '|'.join(terms), page)
    return {'total': total, 'page': page, 'page_size': PAGE_SIZE, 'results': results}


def run_query(store: PageStore, query: str, page: int) -> tuple[int, list[dict]]:
    total, *rows = store.client.execute_command(
        'FT.SEARCH', store.index, query,
        'RETURN', '3', 'title', 'description', 'content',
        'SUMMARIZE', 'FIELDS', '1', 'content', 'FRAGS', '2', 'LEN', '20',
        'HIGHLIGHT', 'FIELDS', '1', 'content', 'TAGS', MATCH_START, MATCH_END,
        'SCORER', 'BM25STD',
        'LIMIT', str((page - 1) * PAGE_SIZE), str(PAGE_SIZE),
        'DIALECT', '2',
    )
    results = []
    for key, values in zip(rows[::2], rows[1::2]):
        fields = dict(zip(values[::2], values[1::2]))
        snippet = fields.get('content', '')
        if MATCH_START not in snippet:
            snippet = fields.get('description') or snippet[:200]
        results.append({
            'url': key.removeprefix(store.prefix),
            'title': fields.get('title', ''),
            'snippet': split_matches(snippet),
        })
    return total, results


def split_matches(snippet: str) -> list[dict]:
    """Split a snippet into parts, so clients can highlight without HTML."""
    parts = re.split(f'{MATCH_START}(.*?){MATCH_END}', snippet)
    return [{'text': text, 'match': i % 2 == 1} for i, text in enumerate(parts) if text]
