import pytest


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


@pytest.mark.parametrize("query, page", [
    ("zebra?", "zebra"),
    ("(zebra) | \"facts\" @title:{x", None),
    ("vitamin c", "zebra"),
    ("user-agent", "python"),
    ("javascript: basics", "python"),
    ("back\\slash \x00 `tick`", None),
    ("“zebra” – …", None),
    ("is a", None),
    ("3.13 zebra", None),
])
def test_special_characters_do_not_break_search(client, pages, query, page):
    response = search(client, query)

    assert response.status_code == 200
    if page:
        assert [r["url"] for r in response.get_json()["results"]] == [f"{pages}/{page}"]


@pytest.mark.parametrize("body", [
    {"query": 123}, {"query": None}, {"query": ["zebra"]}, {"query": "???"},
    {"query": "z"}, {"query": "z" * 101}, {}, ["zebra"], "zebra",
])
def test_invalid_input_is_rejected(client, body):
    response = client.post("/search", json=body)

    assert response.status_code == 400
    assert response.get_json()["error"]
