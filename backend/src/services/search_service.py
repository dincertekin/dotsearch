import re
import redis
from config import Config
from services.redis_client import redis_search_client

# Characters RediSearch splits words on when indexing, plus backslash and
# control characters. Splitting queries the same way keeps them matching.
SEPARATORS = re.compile(r'[\x00-\x20,./(){}\[\]:;~!@#$%^&*\-=+|\'`"<>?\\]+')

def build_search_query(query: str) -> str:
    """Turn user input into a RediSearch query, or '' if it has no words."""
    words = SEPARATORS.sub(' ', query).split()
    # Match the last word as a prefix; RediSearch needs at least 2 characters.
    if words and len(words[-1]) >= 2:
        words[-1] += '*'
    return ' '.join(words)

def execute_search(query):
    if not isinstance(query, str):
        return {"error": "Query must be text.", "status": 400}

    sanitized_query = query.strip()

    if not (2 <= len(sanitized_query) <= 100):
        return {"error": "Query length must be between 2 and 100 characters.", "status": 400}

    search_query = build_search_query(sanitized_query)
    if not search_query:
        return {"error": "Query must contain letters or numbers.", "status": 400}

    try:
        search_results = redis_search_client.execute_command(
            'FT.SEARCH', Config.INDEX_NAME, search_query,
            'RETURN', '2', 'title', 'description'
        )

        formatted_results = []
        for i in range(1, len(search_results), 2):
            url = search_results[i].removeprefix('url:')
            fields = search_results[i + 1]

            result_dict = {}
            for j in range(0, len(fields), 2):
                result_dict[fields[j]] = fields[j + 1]

            formatted_results.append({
                'url': url,
                'title': result_dict.get('title') or 'No title',
                'description': result_dict.get('description') or 'No description available',
            })

        return {
            "data": {
                'query': sanitized_query,
                'results': formatted_results
            },
            "status": 200
        }

    except redis.exceptions.RedisError as e:
        print(f"[Redis Error] Query: {sanitized_query}, Error: {e}")
        return {"error": "Database search failed.", "status": 500}
