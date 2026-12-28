import math

from dotsearch.store import MIN_RANK, PageStore

DAMPING = 0.85  # chance that a reader follows a link instead of starting somewhere new
MAX_ROUNDS = 50
TOLERANCE = 1e-6


def pagerank(links: list[list[int]]) -> list[float]:
    """How likely a reader who keeps following links is to be on each page.

    links[i] holds the pages that page i links to. The results add up to 1.
    """
    count = len(links)
    if not count:
        return []
    ranks = [1 / count] * count
    for _ in range(MAX_ROUNDS):
        received = [0.0] * count
        dead_ends = 0.0
        for rank, targets in zip(ranks, links):
            if targets:
                share = rank / len(targets)
                for target in targets:
                    received[target] += share
            else:
                dead_ends += rank
        base = (1 - DAMPING + DAMPING * dead_ends) / count
        new = [base + DAMPING * value for value in received]
        change = sum(abs(a - b) for a, b in zip(new, ranks))
        ranks = new
        if change < TOLERANCE:
            break
    return ranks


def scale(ranks: list[float]) -> list[float]:
    """Turn ranks into search scores from MIN_RANK to 1.

    A few pages get most of the links, so use a logarithm: otherwise they would
    get the whole boost and the rest nothing.
    """
    if not ranks:
        return []
    low, high = math.log(min(ranks)), math.log(max(ranks))
    if high - low < 1e-3:
        return [MIN_RANK] * len(ranks)
    return [
        round(MIN_RANK + (1 - MIN_RANK) * (math.log(rank) - low) / (high - low), 3)
        for rank in ranks
    ]


def resolve(url: str, aliases: dict[str, str]) -> str:
    """Follow redirects and canonical URLs to where a link really leads."""
    visited = set()
    while url in aliases and url not in visited:
        visited.add(url)
        url = aliases[url]
    return url


def update_ranks(store: PageStore) -> int:
    """Rank every saved page by the links between them. Returns the page count."""
    pages = store.links()
    aliases = store.aliases()
    numbers = {url: number for number, url in enumerate(pages)}
    links = []
    for url, targets in pages.items():
        found = {numbers.get(resolve(target, aliases)) for target in targets}
        links.append(list(found - {None, numbers[url]}))
    store.save_ranks(dict(zip(pages, scale(pagerank(links)))))
    return len(pages)
