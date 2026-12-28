import re
from collections import Counter

from dotsearch.store import PageStore
from dotsearch.text import STOPWORDS, WORD, fold

MAX_SUGGESTIONS = 8
MAX_LENGTH = 60  # longer titles and headings don't make good searches
PAGES = 50  # best matching pages to take suggestions from

NUMBERING = re.compile(r'^(\d+\.)+\s+')  # "5.1.3. List Comprehensions"
SITE_NAME = re.compile(r'\s+[-|·:]\s+.*$')  # "Zebra - Wikipedia"
EDIT_LINK = re.compile(r'\s*\[[^\]]*\]$')  # "History [edit]"


def suggest(store: PageStore, query: str) -> list[str]:
    """Complete a search with titles and headings of crawled pages."""
    typed = [word for word in map(fold, WORD.findall(query)) if word]
    if not typed:
        return []
    # The last word may be unfinished, so "th" and "in" can still become words
    *rest, last = typed
    rest = [word for word in rest if word not in STOPWORDS]
    terms = list(rest)
    if len(last) >= 2 and not (rest and last in STOPWORDS):
        terms.append(f'{last}*')
    if not terms:
        return []

    _, *rows = store.client.execute_command(
        'FT.SEARCH', store.index, f'@title_terms|headings_terms:({" ".join(terms)})',
        'RETURN', '2', 'title', 'headings',
        'LIMIT', '0', str(PAGES),
        'DIALECT', '2',
    )

    counts = Counter()
    phrases = {}
    for values in rows[1::2]:
        fields = dict(zip(values[::2], values[1::2]))
        found = {}
        for text in [SITE_NAME.sub('', fields.get('title', '')), *fields.get('headings', '').splitlines()]:
            phrase = EDIT_LINK.sub('', NUMBERING.sub('', text)).strip(' :')
            words = [fold(word) for word in WORD.findall(phrase)]
            if (
                len(phrase) <= MAX_LENGTH
                and all(word in words for word in rest)
                and any(word.startswith(last) for word in words)
            ):
                found.setdefault(' '.join(words), phrase)
        counts.update(found.keys())
        phrases = found | phrases

    start = ' '.join(typed)
    ranked = sorted(counts, key=lambda key: (not key.startswith(start), -counts[key], len(key), key))
    return [phrases[key] for key in ranked if key != start][:MAX_SUGGESTIONS]
