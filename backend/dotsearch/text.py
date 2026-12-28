import re
import threading
import unicodedata
from functools import lru_cache

import snowballstemmer

TYPOGRAPHIC = str.maketrans({
    '“': '"', '”': '"', '„': '"', '«': '"', '»': '"',
    '‘': "'", '’': "'", '–': '-', '—': '-', '…': '...',
    '¶': ' ',  # heading links in documentation
})
# The characters RediSearch splits words on, plus backslash.
SEPARATORS = r'\s,./(){}\[\]:;~!@#$%^&*\-=+|\'`"<>?\\'
WORD = re.compile(f'[^{SEPARATORS}]+')

STEMMERS = {'en': snowballstemmer.stemmer('english'), 'tr': snowballstemmer.stemmer('turkish')}
stemmer_lock = threading.Lock()  # stemmers keep state while they work

STOPWORDS = frozenset(
    'a is the an and are as at be but by for if in into it no not of on or such that their then '
    'there these they this to was will with ve bir bu da de ile icin'.split()
)


def clean_text(text: str) -> str:
    """Use plain punctuation, drop control characters and collapse whitespace."""
    text = text.translate(TYPOGRAPHIC)
    text = ''.join(c if c.isprintable() else ' ' for c in text)
    return ' '.join(text.split())


def detect_language(declared: str, text: str) -> str:
    """'tr', 'en' or '' for others. Many Turkish sites wrongly declare English."""
    sample = text[:20_000]
    letters = sum(c.isalpha() for c in sample)
    turkish = sum(c in 'ğĞışŞİ' for c in sample)
    if letters and turkish / letters > 0.02:
        return 'tr'
    language = declared.strip().lower()[:2]
    return language if language in STEMMERS else '' if language else 'en'


@lru_cache(200_000)
def fold(word: str) -> str:
    """Drop case and accents, so 'isik' finds 'Işık' and 'guzel' finds 'güzel'."""
    word = word.replace('İ', 'i').casefold().replace('ı', 'i')
    word = unicodedata.normalize('NFKD', word)
    return ''.join(c for c in word if not unicodedata.combining(c) and WORD.fullmatch(c))


@lru_cache(200_000)
def stem(word: str, language: str) -> str:
    """The folded root of a word, tagged with its language: 'kitaplar' -> 'kitap_tr'."""
    if language == 'tr':
        word = word.replace('I', 'ı').replace('İ', 'i')
    with stemmer_lock:
        root = STEMMERS[language].stemWord(word.lower())
    return f'{fold(root)}_{language}'


def split_words(text: str) -> list[str]:
    """Words worth searching for."""
    return [word for word in WORD.findall(text) if fold(word) and fold(word) not in STOPWORDS]


def index_terms(text: str, language: str) -> str:
    """What RediSearch indexes for a text: its folded words and their roots."""
    terms = []
    for word in split_words(text):
        terms.append(fold(word))
        if language:
            terms.append(stem(word, language))
    return ' '.join(terms)


def query_terms(word: str) -> set[str]:
    """Everything a searched word matches. Its language is unknown, so try each."""
    return {fold(word), *(stem(word, language) for language in STEMMERS)}
