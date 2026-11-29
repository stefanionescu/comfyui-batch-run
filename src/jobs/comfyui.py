"""Find Comfy Desktop's ComfyUI, and read its answers."""

from __future__ import annotations

import re
import json
from typing import TYPE_CHECKING, cast
import urllib.request

from ..config.batch import PORT_LOCKS
from ..state.errors import BatchError
from ..config.messages import NO_ANSWER, PORT_FILES

if TYPE_CHECKING:
    from ..state.parsing import Json


def read_port() -> int:
    """Read the port of Comfy Desktop's ComfyUI from the name of its port file.

    Returns:
        The port that the port file names.

    Raises:
        BatchError: Comfy Desktop has no port file, or more than one.

    """
    locks = list(PORT_LOCKS.glob('port-*.json'))
    if len(locks) != 1:
        message = PORT_FILES.format(count=len(locks), folder=PORT_LOCKS)
        raise BatchError(message)
    return int(re.findall(r'\d+', locks[0].stem)[0])


def read_url(url: str) -> dict[str, Json]:
    """Read one JSON answer from ComfyUI.

    Args:
        url: The address on ComfyUI to read, such as its list of nodes.

    Returns:
        The JSON object that ComfyUI answers with.

    Raises:
        BatchError: ComfyUI does not answer.

    """
    try:
        with urllib.request.urlopen(url) as reply:  # noqa: S310 # The URL is ComfyUI on this machine.
            return cast('dict[str, Json]', json.load(reply))
    except OSError as error:
        message = NO_ANSWER.format(url=url, error=error)
        raise BatchError(message) from error
