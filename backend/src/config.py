import os

class Config:
    REDIS_HOST = os.getenv('REDIS_HOST', 'localhost')
    REDIS_PORT = int(os.getenv('REDIS_PORT', 6379))
    INDEX_NAME = os.getenv('REDIS_INDEX_NAME', 'my_index')
    API_HOST = os.getenv('API_HOST', '127.0.0.1')
    API_DEBUG = os.getenv('API_DEBUG', '0') == '1'
