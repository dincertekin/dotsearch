import os

class Config:
    REDIS_HOST = os.getenv('REDIS_HOST', 'localhost')
    REDIS_PORT = int(os.getenv('REDIS_PORT', 6379))
    INDEX_NAME = os.getenv('REDIS_INDEX_NAME', 'my_index')
