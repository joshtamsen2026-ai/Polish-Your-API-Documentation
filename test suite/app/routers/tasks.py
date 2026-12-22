# exercises/test-suite/app/routers/tasks.py
# L11 — Task endpoints and their documentation

from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Path, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from sqlalchemy import select

from app.schemas.task import (
    ErrorResponse,
    MessageResponse,
    TaskCreate,
    TaskPatch,
    TaskResponse,
    ValidationErrorResponse,
)
from app.models.task import Task
from app.database import get_db

router = APIRouter()

# The upper limit is the largest value an INTEGER column is guaranteed to hold.
# Without it, a huge ID crashes the database driver instead of returning an error.
TaskId = Annotated[int, Path(description="ID of the task", le=2**31 - 1, examples=[1])]


# --- Documented error responses ---------------------------------------------


def error_response(description: str, model: type, example: dict[str, Any]) -> dict[str, Any]:
    """Build one entry for an endpoint's `responses` argument."""
    return {
        "description": description,
        "model": model,
        "content": {"application/json": {"example": example}},
    }


NOT_FOUND = error_response(
    "No task has that ID", ErrorResponse, {"detail": "Task 999 not found"}
)
DUPLICATE_TITLE = error_response(
    "Another task already has that title",
    ErrorResponse,
    {"detail": "A task with that title already exists"},
)
INVALID_ID = error_response(
    "The task ID is not a valid integer",
    ValidationErrorResponse,
    {
        "detail": [
            {
                "type": "int_parsing",
                "loc": ["path", "task_id"],
                "msg": "Input should be a valid integer, unable to parse string as an integer",
                "input": "abc",
            }
        ]
    },
)
INVALID_DATA = error_response(
    "The request data is invalid",
    ValidationErrorResponse,
    {
        "detail": [
            {
                "type": "string_too_short",
                "loc": ["body", "title"],
                "msg": "String should have at least 1 character",
                "input": "",
                "ctx": {"min_length": 1},
            }
        ]
    },
)


# --- Helper -----------------------------------------------------------------


def commit_or_409(db: Session) -> None:
    """Save changes, or raise a 409 if the title is already taken.

    The unique title is the only database rule that a validated request can break.
    Letting the database check it also covers two requests arriving at the same time.
    """
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409, detail="A task with that title already exists"
        ) from None


# --- Endpoints --------------------------------------------------------------


@router.post(
    "/",
    response_model=TaskResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a task",
    response_description="The new task, including its ID",
    responses={409: DUPLICATE_TITLE, 422: INVALID_DATA},
)
def create_task(task: TaskCreate, db: Session = Depends(get_db)):
    """
    Add a new task to the list.

    - **title**: required, 1 to 200 characters, and must be unique
    - **description**: optional, up to 500 characters
    - **completed**: optional, defaults to `false`
    """
    db_task = Task(**task.model_dump())
    db.add(db_task)
    commit_or_409(db)
    db.refresh(db_task)
    return db_task


@router.get(
    "/",
    response_model=list[TaskResponse],
    summary="List all tasks",
    response_description="Every task, or an empty list",
)
def list_tasks(db: Session = Depends(get_db)):
    """
    Return every task in the list.

    - Includes both completed and unfinished tasks
    - Returns an empty list `[]` when there are no tasks
    """
    return db.execute(select(Task)).scalars().all()


@router.get(
    "/{task_id}",
    response_model=TaskResponse,
    summary="Get one task",
    response_description="The requested task",
    responses={404: NOT_FOUND, 422: INVALID_ID},
)
def get_task(task_id: TaskId, db: Session = Depends(get_db)):
    """
    Return a single task by its ID.

    - **task_id**: the ID returned when the task was created
    """
    task = db.get(Task, task_id)
    if not task:
        raise HTTPException(status_code=404, detail=f"Task {task_id} not found")
    return task


@router.patch(
    "/{task_id}",
    response_model=TaskResponse,
    summary="Update a task",
    response_description="The task after the update",
    responses={404: NOT_FOUND, 409: DUPLICATE_TITLE, 422: INVALID_DATA},
)
def patch_task(task_id: TaskId, task_data: TaskPatch, db: Session = Depends(get_db)):
    """
    Change one or more fields of a task. Fields you leave out stay the same.

    - **task_id**: the ID of the task to update
    - **title**: 1 to 200 characters, and must be unique
    - **description**: up to 500 characters, or `null` to clear it
    - **completed**: `true` or `false`
    """
    task = db.get(Task, task_id)
    if not task:
        raise HTTPException(status_code=404, detail=f"Task {task_id} not found")
    for field, value in task_data.model_dump(exclude_unset=True).items():
        setattr(task, field, value)
    commit_or_409(db)
    db.refresh(task)
    return task


@router.delete(
    "/{task_id}",
    response_model=MessageResponse,
    summary="Delete a task",
    response_description="Confirmation that the task was deleted",
    responses={404: NOT_FOUND, 422: INVALID_ID},
)
def delete_task(task_id: TaskId, db: Session = Depends(get_db)):
    """
    Permanently remove a task.

    - **task_id**: the ID of the task to delete
    - This cannot be undone
    - The title becomes available for a new task
    """
    task = db.get(Task, task_id)
    if not task:
        raise HTTPException(status_code=404, detail=f"Task {task_id} not found")
    db.delete(task)
    db.commit()
    return {"message": f"Task {task_id} deleted"}
