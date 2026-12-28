def search(client, query):
    return client.post("/search", json={"query": query})


def test_returns_page_url_title_and_description(client, pages):
    response = search(client, "zebra")

    assert response.status_code == 200
    assert response.get_json()["results"] == [{
        "url": f"{pages}/zebra",
        "title": "Zebra facts",
        "description": "All about zebras",
    }]


def test_empty_description_gets_a_fallback(client, pages):
    results = search(client, "python").get_json()["results"]

    assert results[0]["description"] == "No description available"


def test_code_related_queries_are_allowed(client, pages):
    response = search(client, "python eval")

    assert response.status_code == 200
    assert response.get_json()["results"][0]["url"] == f"{pages}/python"
