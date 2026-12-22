# tests/test_tasks.py
# Module 5, L11 — Tests for the Task CRUD API
#
# Every test uses the `client` fixture from conftest.py, so each one starts with
# an empty database and they can run in any order.

import pytest

# --- Helper -----------------------------------------------------------------


def create_task(client, **fields):
    """Add a task through the API and return it, for tests that need one to exist."""
    body = {"title": "Study FastAPI", "description": "Finish Module 5", **fields}
    response = client.post("/tasks/", json=body)
    assert response.status_code == 201
    return response.json()


# --- Create, read, update, delete -------------------------------------------


def test_create_task(client):
    # Arrange
    new_task = {"title": "Study FastAPI", "description": "Finish Module 5"}

    # Act
    response = client.post("/tasks/", json=new_task)

    # Assert
    assert response.status_code == 201
    body = response.json()
    assert isinstance(body["id"], int)
    assert body["title"] == "Study FastAPI"
    assert body["description"] == "Finish Module 5"
    assert body["completed"] is False  # not sent, so it should use the default


def test_list_tasks(client):
    # Arrange
    first = create_task(client, title="Study FastAPI")
    second = create_task(client, title="Write tests")

    # Act
    response = client.get("/tasks/")

    # Assert
    assert response.status_code == 200
    tasks = response.json()
    assert isinstance(tasks, list)
    assert len(tasks) == 2
    assert first in tasks
    assert second in tasks


def test_get_task_by_id(client):
    # Arrange: two tasks, so returning the wrong one would fail the test
    create_task(client, title="Study FastAPI")
    wanted = create_task(client, title="Write tests")

    # Act
    response = client.get(f"/tasks/{wanted['id']}")

    # Assert
    assert response.status_code == 200
    assert response.json() == wanted


def test_patch_task(client):
    # Arrange
    task = create_task(client)

    # Act: only send `completed`
    response = client.patch(f"/tasks/{task['id']}", json={"completed": True})

    # Assert: `completed` changed and everything else stayed the same
    assert response.status_code == 200
    assert response.json() == {**task, "completed": True}

    # The change was saved, not just returned
    saved = client.get(f"/tasks/{task['id']}")
    assert saved.json() == {**task, "completed": True}


def test_delete_task(client):
    # Arrange
    task = create_task(client)

    # Act
    response = client.delete(f"/tasks/{task['id']}")

    # Assert
    assert response.status_code == 200
    assert response.json() == {"message": f"Task {task['id']} deleted"}

    # Follow-up GET to prove it is really gone
    assert client.get(f"/tasks/{task['id']}").status_code == 404


# --- Error cases (404, 422, 409) --------------------------------------------


def test_get_nonexistent_task_returns_404(client):
    # Arrange: the database is empty, so no ID exists
    missing_id = 999

    # Act
    response = client.get(f"/tasks/{missing_id}")

    # Assert
    assert response.status_code == 404
    assert response.json()["detail"] == "Task 999 not found"


def test_patch_nonexistent_task_returns_404(client):
    # Arrange: the database is empty, so no ID exists
    missing_id = 999

    # Act
    response = client.patch(f"/tasks/{missing_id}", json={"completed": True})

    # Assert
    assert response.status_code == 404
    assert response.json()["detail"] == "Task 999 not found"


def test_delete_nonexistent_task_returns_404(client):
    # Arrange: one real task, which should not be touched
    task = create_task(client)
    missing_id = task["id"] + 1

    # Act
    response = client.delete(f"/tasks/{missing_id}")

    # Assert
    assert response.status_code == 404
    assert response.json()["detail"] == f"Task {missing_id} not found"
    assert client.get("/tasks/").json() == [task]


def test_create_task_invalid_data_returns_422(client):
    # Arrange
    bad_task = {"title": ""}  # title needs at least 1 character

    # Act
    response = client.post("/tasks/", json=bad_task)

    # Assert
    assert response.status_code == 422
    assert response.json()["detail"][0]["loc"] == ["body", "title"]
    assert client.get("/tasks/").json() == []  # nothing was saved


def test_duplicate_task_title_returns_409(client):
    # Arrange
    original = create_task(client, title="Study FastAPI")

    # Act
    response = client.post("/tasks/", json={"title": "Study FastAPI"})

    # Assert
    assert response.status_code == 409
    assert response.json()["detail"] == "A task with that title already exists"
    assert client.get("/tasks/").json() == [original]  # still only the first one


def test_patch_duplicate_title_returns_409(client):
    # Arrange
    create_task(client, title="Study FastAPI")
    task = create_task(client, title="Write tests")

    # Act: rename the second task to the first one's title
    response = client.patch(f"/tasks/{task['id']}", json={"title": "Study FastAPI"})

    # Assert
    assert response.status_code == 409
    assert response.json()["detail"] == "A task with that title already exists"
    assert client.get(f"/tasks/{task['id']}").json() == task  # unchanged


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("title", None),
        ("title", ""),
        ("title", "x" * 201),
        ("description", "x" * 501),
        ("completed", None),
    ],
)
def test_patch_invalid_data_returns_422(client, field, value):
    # Arrange
    task = create_task(client)

    # Act
    response = client.patch(f"/tasks/{task['id']}", json={field: value})

    # Assert
    assert response.status_code == 422
    assert response.json()["detail"][0]["loc"] == ["body", field]
    assert client.get("/tasks/").json() == [task]  # unchanged


def test_patch_null_description_clears_it(client):
    # Arrange
    task = create_task(client)

    # Act: description is the one field that is allowed to be null
    response = client.patch(f"/tasks/{task['id']}", json={"description": None})

    # Assert
    assert response.status_code == 200
    assert response.json() == {**task, "description": None}


@pytest.mark.parametrize("method", ["GET", "PATCH", "DELETE"])
@pytest.mark.parametrize("bad_id", ["abc", 10**20])
def test_invalid_task_id_returns_422(client, method, bad_id):
    # Arrange: PATCH needs a valid body, so only the ID can be at fault
    body = {"completed": True} if method == "PATCH" else None

    # Act
    response = client.request(method, f"/tasks/{bad_id}", json=body)

    # Assert
    assert response.status_code == 422
    assert response.json()["detail"][0]["loc"] == ["path", "task_id"]
