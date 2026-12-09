"""Abstract class which all exercise types' graders should implement."""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any


@dataclass
class GradingResult:
    """What grading one submission produced. grade is in [0, 1], or None when partial
    grading is unavailable for the exercise type. equivalent may be None for future
    types where equivalence cannot be decided.
    """

    grade: float | None
    equivalent: bool | None
    counterexample: str | None
    feedback: str | None


class Grader(ABC):
    """Base class for grading submissions of one type of exercise (e.g. DFAs).

    Subclasses implement the checks. This base class implements a common grade method
    that combines the checks into a result and student-facing feedback.
    """

    @abstractmethod
    def validate(self, obj: dict[str, Any]) -> None:
        """Raises pydantic.ValidationError or ValueError if obj is not valid."""
        ...

    @abstractmethod
    def check_equivalence(self, submission: object, solution: object) -> bool:
        """Returns True iff submission accepts exactly the same language as solution."""
        ...

    @abstractmethod
    def find_counterexample(self, submission: object, solution: object) -> str | None:
        """Find a string that is in the symmetric difference of submission and solution, or
        None if the two are equivalent.
        """
        ...

    @abstractmethod
    def partial_grade(self, submission: object, solution: object) -> float | None:
        """Return a grade for an incorrect submission in [0.0, 1.0] or None if this
        exercise does not support partial grading.
        """
        ...

    def grade(self, submission: object, solution: object) -> GradingResult:
        equivalent = self.check_equivalence(submission, solution)
        if equivalent:
            return GradingResult(
                grade=1.0, equivalent=True, counterexample=None, feedback=None
            )

        counterexample = self.find_counterexample(submission, solution)
        if counterexample is None:
            feedback = "Your submission is not equivalent to the solution."
        elif counterexample == "":
            feedback = "Your submission incorrectly handles the empty string ε."
        else:
            feedback = (
                f"Your submission incorrectly handles the string '{counterexample}'."
            )
        return GradingResult(
            grade=self.partial_grade(submission, solution),
            equivalent=False,
            counterexample=counterexample,
            feedback=feedback,
        )
