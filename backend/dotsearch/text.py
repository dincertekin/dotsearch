# RediSearch only splits words on ASCII punctuation. Turning typographic
# punctuation into ASCII, in pages and in queries, keeps “zebra” findable.
TYPOGRAPHIC = str.maketrans({
    '“': '"', '”': '"', '„': '"', '«': '"', '»': '"',
    '‘': "'", '’': "'", '–': '-', '—': '-', '…': '...',
})


def clean_text(text: str) -> str:
    """Use plain punctuation, drop control characters and collapse whitespace."""
    text = text.translate(TYPOGRAPHIC)
    text = ''.join(c if c.isprintable() else ' ' for c in text)
    return ' '.join(text.split())
