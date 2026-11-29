"""Register the batch route, which checks a batch file from the page on this ComfyUI and starts its run."""

from __future__ import annotations

import re
import json
from typing import TYPE_CHECKING, cast
import asyncio
from pathlib import Path
from datetime import datetime
from functools import partial
from concurrent.futures import ThreadPoolExecutor

from server import PromptServer
from aiohttp import web
import folder_paths
from comfy.cli_args import args

from .access import build_local_route
from ..jobs.run import run_batch
from ..jobs.prepare import prepare_batch
from ..config.messages import BATCH_FIELDS
from ..config.security import ROUTES

if TYPE_CHECKING:
    from collections.abc import Callable

    from ..state.results import Json

# A character of a batch file's name that the name of its folder does not keep, which becomes a hyphen there.
_UNSAFE_CHARACTER = re.compile(r'[^A-Za-z0-9._-]')

# The fields of a request, in the names the page sends them.
_FIELDS = frozenset({'name', 'batch', 'prompt', 'clientId'})


async def _start_batch(request: web.Request, *, worker: ThreadPoolExecutor) -> dict[str, Json]:
    """Write a batch from the page into a new folder of the output folder, check every job, and start its run.

    The batch file comes as the text that the user saved, and batch.json keeps it as it is, in UTF-8 on every system.
    So the check reads it as the command reads its own, and stops on a key that it gives twice. The check reads
    ComfyUI's list of nodes from this same server, so it runs on a thread while the server answers. The worker thread
    then runs the batch and sends its lines to the page that sent it. A failure of the run raises in the
    worker, and asyncio writes it to ComfyUI's log, as nothing waits for the run.

    Args:
        request: The request whose body holds the file's name, its text, the prompt and the page's client ID.
        worker: The one worker thread that runs every batch.

    Returns:
        The batch folder, relative to the output folder, and the number of jobs.

    Raises:
        web.HTTPBadRequest: When the body is not a JSON object of exactly the four fields, with the name, the batch
            file and the client ID as text.

    """
    try:
        document = cast('object', await request.json())
    except ValueError:
        raise web.HTTPBadRequest(text=BATCH_FIELDS) from None
    fields = cast('dict[str, Json]', document) if isinstance(document, dict) else {}
    name, batch, client_id = fields.get('name'), fields.get('batch'), fields.get('clientId')
    if (
        fields.keys() != _FIELDS
        or not isinstance(name, str)
        or not isinstance(batch, str)
        or not isinstance(client_id, str)
    ):
        raise web.HTTPBadRequest(text=BATCH_FIELDS)
    output_folder = Path(folder_paths.get_output_directory())
    started = datetime.now().astimezone().strftime('%Y%m%d-%H%M%S')
    folder = output_folder / 'batches' / f'{_UNSAFE_CHARACTER.sub("-", name.removesuffix(".json"))}-{started}'
    folder.mkdir(parents=True)
    (folder / 'batch.json').write_text(batch, encoding='utf-8')
    (folder / 'prompt.json').write_text(json.dumps(fields['prompt'], indent=2))
    server = PromptServer.instance
    url = f'http://127.0.0.1:{cast("int", server.port)}'
    send = cast('Callable[[str, dict[str, Json], str], None]', server.send_sync)
    count = await asyncio.to_thread(prepare_batch, folder, url)
    run = partial(run_batch, folder, url, (), lambda text: send('batch-run.report', {'text': text}, client_id))
    asyncio.get_running_loop().run_in_executor(worker, run)
    return {'folder': folder.relative_to(output_folder).as_posix(), 'jobs': count}


def register_routes() -> None:
    """Register the batch route as a change, which only the local page may send, and no page of a multi-user ComfyUI.

    One worker thread runs every batch that the route starts, so batches run one after another.
    """
    worker = ThreadPoolExecutor(max_workers=1)
    route = build_local_route(partial(_start_batch, worker=worker), is_mutation=True, is_multi_user=args.multi_user)
    PromptServer.instance.routes.post(ROUTES['BATCHES'])(route)


__all__ = ['register_routes']
