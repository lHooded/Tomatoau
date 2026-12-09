"""Stub is a minimal exercise type, used for testing implementing a new exercise type. Stub
compares a single string value against the solution. It is not useful for teaching
anything, it just allows us to build and test the machinery for supporting a second
exercise type before we introduce something useful.
"""

from typing import Any

from pydantic import BaseModel, Field

from src.grading.base import Grader, GradingResult


class StubSchema(BaseModel):
    value: str = Field(min_length=1)


class StubGrader(Grader):
    def validate(self, obj: dict[str, Any]) -> None:
        StubSchema.model_validate(obj)

    def check_equivalence(self, submission: object, solution: object) -> bool:
        return submission == solution

    def find_counterexample(self, submission: object, solution: object) -> str | None:
        if submission == solution:
            return None
        return "values differ"

    def partial_grade(self, submission: object, solution: object) -> None:
        return None

    def grade(self, submission: object, solution: object) -> GradingResult:
        if submission == solution:
            return GradingResult(
                grade=1.0, equivalent=True, counterexample=None, feedback=None
            )
        return GradingResult(
            grade=None,
            equivalent=False,
            counterexample="values differ",
            feedback="Your stub value does not match the solution.",
        )
