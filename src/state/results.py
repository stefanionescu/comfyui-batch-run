"""How one job of a batch ended, as results.json keeps it, and the type of the JSON values the pack reads."""

from __future__ import annotations

from dataclasses import field, dataclass

# A JSON value, as the pack reads it from ComfyUI and a batch file, and writes it.
type Json = bool | int | float | str | list[Json] | dict[str, Json] | None


@dataclass
class JobResult:
    """How one job ended and why, the files it saved, and the warnings its nodes showed.

    Attributes:
        ending: done, stopped, rejected, error or interrupted, or unknown when ComfyUI closed the connection first.
        saved: Each file the job saved, by its path in ComfyUI's output folder.
        warnings: The warnings of each node of the job that showed any, as its log line lists them.
        stopped: The node and the message of each failure of the job: the stop of a node, or the items that a node
            left out and the next Run makes again.
        rejected: The node and the errors of each node of the job that ComfyUI's input check refused, and the error
            of a prompt that ComfyUI did not queue.
        error: The node and the message of the last error event that ComfyUI sent for a node of the job, or else of
            the error that ended the prompt, or none.

    """

    ending: str
    saved: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    stopped: list[dict[str, Json]] = field(default_factory=list)
    rejected: list[dict[str, Json]] = field(default_factory=list)
    error: dict[str, Json] | None = None
