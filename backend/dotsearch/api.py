import os

import redis
from flask import Flask, jsonify, request

from dotsearch.search import search
from dotsearch.store import PageStore
from dotsearch.suggest import suggest
from dotsearch.text import WORD, clean_text, split_words

MAX_QUERY_LENGTH = 200
MAX_PAGE = 1000


def create_app(store: PageStore) -> Flask:
    # STATIC_DIR is the built search page; during development Vite serves it.
    app = Flask(__name__, static_folder=os.getenv('STATIC_DIR'), static_url_path='/')

    @app.get('/')
    def index():
        if not app.static_folder:
            return jsonify(error='The search page is not built. See the README.'), 404
        return app.send_static_file('index.html')

    @app.get('/api/search')
    def search_pages():
        query = clean_text(request.args.get('q', ''))
        page = request.args.get('page', 1, type=int)
        if not WORD.search(query):
            return jsonify(error='Type a word to search for.'), 400
        if len(query) > MAX_QUERY_LENGTH:
            return jsonify(error=f'Searches can have up to {MAX_QUERY_LENGTH} characters.'), 400
        if not 1 <= page <= MAX_PAGE:
            return jsonify(error='There is no such page.'), 400
        return jsonify(search(store, split_words(query), page))

    @app.get('/api/suggest')
    def suggest_searches():
        query = clean_text(request.args.get('q', ''))[:MAX_QUERY_LENGTH]
        return jsonify(suggestions=suggest(store, query))

    @app.errorhandler(redis.RedisError)
    def redis_failed(error):
        app.logger.error('Search failed: %s', error)
        return jsonify(error='Search is not available right now.'), 503

    return app
