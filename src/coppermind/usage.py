from dataclasses import dataclass


@dataclass(frozen=True)
class Usage:
    """Token counts for one model call."""
    prompt_tokens: int
    completion_tokens: int

    @property
    def total(self) -> int:
        return self.prompt_tokens + self.completion_tokens

    def __add__(self, other: "Usage") -> "Usage":
        """Add two counts together, e.g. to keep a running total for a session."""
        return Usage(
            prompt_tokens=self.prompt_tokens + other.prompt_tokens,
            completion_tokens=self.completion_tokens + other.completion_tokens,
        )


# The starting point for a running total.
ZERO = Usage(prompt_tokens=0, completion_tokens=0)

