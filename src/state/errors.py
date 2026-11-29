"""The error that stops the check or the run of a batch, with a message that says what to change."""


class BatchError(Exception):
    """A batch folder, its prompt, a job or an answer of ComfyUI that stops the check or the run."""
