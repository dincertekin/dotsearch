import argparse
import sys

import redis
import waitress

from dotsearch.api import create_app
from dotsearch.crawler import Crawler
from dotsearch.parser import normalize_url
from dotsearch.rank import update_ranks
from dotsearch.store import connect


def seed_url(value: str) -> str:
    url = normalize_url(value if '://' in value else f'https://{value}')
    if not url:
        raise argparse.ArgumentTypeError(f'not a web address: {value}')
    return url


def crawl(args):
    store = connect()
    store.create_index()
    crawler = Crawler(store, args.urls, args.max, args.delay, args.external, args.restart)
    if crawler.resumed:
        print(f'Continuing the last crawl: {len(crawler.frontier)} pages waiting.')
    try:
        saved = crawler.run()
    finally:  # also when it is stopped with Ctrl+C
        print('Ranking pages by their links...')
        update_ranks(store)
        store.rebuild_index()
    print(f'Done: {saved} pages saved.')
    if len(crawler.frontier):
        print(f'{len(crawler.frontier)} pages still waiting. Run the same command to continue.')


def serve(args):
    store = connect()
    store.create_index()
    print(f'Listening on http://{args.host}:{args.port}')
    waitress.serve(create_app(store), host=args.host, port=args.port)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog='dotsearch', description='A search engine you run yourself.')
    commands = parser.add_subparsers(required=True)

    command = commands.add_parser('crawl', help='crawl sites and index their pages')
    command.add_argument('urls', nargs='+', type=seed_url, metavar='url', help='where to start')
    command.add_argument('-m', '--max', type=int, default=50, help='pages to save (default: 50)')
    command.add_argument('-d', '--delay', type=float, default=1.0,
                         help='seconds between pages (default: 1)')
    command.add_argument('-e', '--external', action='store_true',
                         help='also follow links to other sites')
    command.add_argument('-r', '--restart', action='store_true',
                         help='start over instead of continuing an unfinished crawl')
    command.set_defaults(run=crawl)

    command = commands.add_parser('serve', help='start the search API')
    command.add_argument('--host', default='127.0.0.1', help='use 0.0.0.0 to open it to your network')
    command.add_argument('--port', type=int, default=8000)
    command.set_defaults(run=serve)
    return parser


def main():
    args = build_parser().parse_args()
    try:
        args.run(args)
    except KeyboardInterrupt:
        sys.exit('\nStopped.')
    except redis.ConnectionError as error:
        sys.exit(f'Cannot reach Redis: {error}')
