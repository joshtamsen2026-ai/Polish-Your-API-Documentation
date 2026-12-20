# exercises/test-suite/app/main.py
# L11 — Task API application and documentation metadata

from fastapi import FastAPI
from app.database import Base, engine
from app.routers import tasks

DESCRIPTION = """
A small REST API for managing a to-do list.

## What you can do

- **Create** a task with a unique title
- **Read** every task, or a single task by ID
- **Update** only the fields you send
- **Delete** a task permanently

## Good to know

- Requests and responses are **JSON**.
- Task titles must be **unique**.
- No authentication is required.

## Errors

| Code | Meaning |
|------|---------|
| `404` | No task has that ID |
| `409` | Another task already has that title |
| `422` | The request data is invalid |

Every error response has a `detail` field that explains what went wrong.
"""

TAGS_METADATA = [
    {
        "name": "tasks",
        "description": "Create, read, update and delete **tasks**.",
    },
]

app = FastAPI(
    title="Task API",
    description=DESCRIPTION,
    version="1.0.0",
    openapi_tags=TAGS_METADATA,
)

Base.metadata.create_all(bind=engine)
app.include_router(tasks.router, prefix="/tasks", tags=["tasks"])


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
