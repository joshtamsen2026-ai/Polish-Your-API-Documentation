# tests/test_docs.py
# Tests for the generated API documentation (/docs, /redoc and /openapi.json)

import pytest
from pydantic import BaseModel

from app.schemas import task as schemas

# Every endpoint, with the exact status codes it can return.
ENDPOINTS = {
    ("post", "/tasks/"): {"201", "409", "422"},
    ("get", "/tasks/"): {"200"},
    ("get", "/tasks/{task_id}"): {"200", "404", "422"},
    ("patch", "/tasks/{task_id}"): {"200", "404", "409", "422"},
    ("delete", "/tasks/{task_id}"): {"200", "404", "422"},
}

SCHEMAS = [
    model
    for model in vars(schemas).values()
    if isinstance(model, type)
    and issubclass(model, BaseModel)
    and model.__module__ == schemas.__name__
]


@pytest.fixture
def spec(client):
    """The OpenAPI document that both documentation pages are built from."""
    response = client.get("/openapi.json")
    assert response.status_code == 200
    return response.json()


@pytest.mark.parametrize("url", ["/docs", "/redoc"])
def test_docs_pages_load(client, url):
    response = client.get(url)
    assert response.status_code == 200
    assert "Task API" in response.text


def test_app_metadata(spec):
    assert spec["info"]["title"] == "Task API"
    assert spec["info"]["version"] == "1.0.0"
    assert "## " in spec["info"]["description"]  # Markdown heading
    assert "\n- " in spec["info"]["description"]  # Markdown bullets


def test_every_tag_has_a_description(spec):
    used = {
        tag
        for path in spec["paths"].values()
        for operation in path.values()
        for tag in operation["tags"]
    }
    described = {tag["name"] for tag in spec["tags"] if tag["description"]}
    assert used == described


def test_every_endpoint_is_covered(spec):
    found = {(method, path) for path, ops in spec["paths"].items() for method in ops}
    assert found == set(ENDPOINTS)


@pytest.mark.parametrize(("endpoint", "codes"), ENDPOINTS.items())
def test_endpoint_documentation(spec, endpoint, codes):
    method, path = endpoint
    operation = spec["paths"][path][method]

    assert operation["summary"]
    assert "\n- " in operation["description"]  # Markdown bullets
    assert set(operation["responses"]) == codes
    for response in operation["responses"].values():
        assert response["description"] != "Successful Response"  # FastAPI's default


@pytest.mark.parametrize("model", SCHEMAS, ids=lambda model: model.__name__)
def test_schema_examples_are_valid(model):
    examples = model.model_json_schema()["examples"]
    assert examples
    for example in examples:
        model.model_validate(example)


def test_documented_errors_match_real_errors(client, spec):
    """The example shown for each error is exactly what the API sends back."""
    task = client.post("/tasks/", json={"title": "Study FastAPI"}).json()
    client.post("/tasks/", json={"title": "Write tests"})
    one = f"/tasks/{task['id']}"
    duplicate = {"title": "Study FastAPI"}
    requests = {
        ("post", "/tasks/", "409"): ("/tasks/", duplicate),
        ("post", "/tasks/", "422"): ("/tasks/", {"title": ""}),
        ("get", "/tasks/{task_id}", "404"): ("/tasks/999", None),
        ("get", "/tasks/{task_id}", "422"): ("/tasks/abc", None),
        ("patch", "/tasks/{task_id}", "404"): ("/tasks/999", {"completed": True}),
        ("patch", "/tasks/{task_id}", "409"): ("/tasks/2", duplicate),
        ("patch", "/tasks/{task_id}", "422"): (one, {"title": ""}),
        ("delete", "/tasks/{task_id}", "404"): ("/tasks/999", None),
        ("delete", "/tasks/{task_id}", "422"): ("/tasks/abc", None),
    }
    documented = {
        (method, path, code)
        for (method, path), codes in ENDPOINTS.items()
        for code in codes
        if code.startswith("4")
    }
    assert set(requests) == documented

    for (method, path, code), (url, body) in requests.items():
        response = client.request(method, url, json=body)
        documentation = spec["paths"][path][method]["responses"][code]
        assert response.status_code == int(code)
        assert response.json() == documentation["content"]["application/json"]["example"]
