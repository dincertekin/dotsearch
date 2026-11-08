import redis
from config import Config

# One Redis Stack server holds the crawled pages and the search index over them.
redis_search_client = redis.Redis(
    host=Config.REDIS_HOST,
    port=Config.REDIS_PORT,
    decode_responses=True
)
