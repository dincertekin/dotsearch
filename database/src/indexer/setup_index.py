import redis
from config import Config

def create_search_index(host=Config.REDIS_HOST, port=Config.REDIS_PORT, index_name=Config.INDEX_NAME):
    client = redis.Redis(host=host, port=port, decode_responses=True)

    try:
        client.execute_command('FT.INFO', index_name)
        print(f"Index '{index_name}' already exists.")
    except redis.exceptions.ResponseError:
        print(f"Creating RediSearch index '{index_name}'...")
        client.execute_command(
            'FT.CREATE', index_name,
            'ON', 'JSON',
            'PREFIX', '1', 'url:',
            'SCHEMA',
            '$.title', 'AS', 'title', 'TEXT', 'WEIGHT', '5.0',
            '$.description', 'AS', 'description', 'TEXT', 'WEIGHT', '1.0',
            '$.content', 'AS', 'content', 'TEXT', 'WEIGHT', '1.0'
        )
        print("Index created successfully.")

if __name__ == "__main__":
    create_search_index()
