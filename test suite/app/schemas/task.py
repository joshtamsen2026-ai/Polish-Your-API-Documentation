# exercises/test-suite/app/schemas/task.py
# L11 — Task schemas, with the examples shown in the API documentation

from pydantic import BaseModel, ConfigDict, Field
from typing import Any, Optional


# --- Requests ---------------------------------------------------------------


class TaskCreate(BaseModel):
    """The data needed to create a task."""

    title: str = Field(min_length=1, max_length=200, description="Unique task title")
    description: Optional[str] = Field(None, max_length=500, description="Optional details")
    completed: bool = Field(False, description="Whether the task is done")

    model_config = ConfigDict(
        json_schema_extra={
            "examples": [
                {
                    "title": "Study FastAPI",
                    "description": "Finish Module 5",
                    "completed": False,
                }
            ]
        }
    )


class TaskPatch(BaseModel):
    """The fields to change. Any field left out keeps its current value."""

    # title and completed can be left out but not set to null, because the database
    # requires them. The None default only means "not sent" and is never saved, so the
    # type stays non-optional and the type checker is told to allow the default.
    title: str = Field(  # type: ignore[assignment]
        None, min_length=1, max_length=200, description="New unique title"
    )
    description: Optional[str] = Field(
        None, max_length=500, description="New details, or null to clear them"
    )
    completed: bool = Field(  # type: ignore[assignment]
        None, description="Whether the task is done"
    )

    model_config = ConfigDict(json_schema_extra={"examples": [{"completed": True}]})


# --- Responses --------------------------------------------------------------


class TaskResponse(TaskCreate):
    """A saved task."""

    id: int = Field(description="ID assigned by the database")

    model_config = ConfigDict(
        from_attributes=True,
        json_schema_extra={
            "examples": [
                {
                    "id": 1,
                    "title": "Study FastAPI",
                    "description": "Finish Module 5",
                    "completed": False,
                }
            ]
        },
    )


class MessageResponse(BaseModel):
    """A confirmation message."""

    message: str = Field(description="What happened")

    model_config = ConfigDict(
        json_schema_extra={"examples": [{"message": "Task 1 deleted"}]}
    )


class ErrorResponse(BaseModel):
    """The body of a 404 or 409 error."""

    detail: str = Field(description="What went wrong")

    model_config = ConfigDict(
        json_schema_extra={"examples": [{"detail": "Task 999 not found"}]}
    )


class ValidationErrorItem(BaseModel):
    """One problem found in the request."""

    type: str = Field(description="Machine-readable error type")
    loc: list[str | int] = Field(description="Where the problem is")
    msg: str = Field(description="Human-readable explanation")
    input: Any = Field(description="The value that was rejected")
    ctx: Optional[dict[str, Any]] = Field(None, description="Extra details, if any")

    model_config = ConfigDict(
        json_schema_extra={
            "examples": [
                {
                    "type": "string_too_short",
                    "loc": ["body", "title"],
                    "msg": "String should have at least 1 character",
                    "input": "",
                    "ctx": {"min_length": 1},
                }
            ]
        }
    )


class ValidationErrorResponse(BaseModel):
    """The body of a 422 error, listing every problem found."""

    detail: list[ValidationErrorItem]

    model_config = ConfigDict(
        json_schema_extra={
            "examples": [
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
                }
            ]
        }
    )
