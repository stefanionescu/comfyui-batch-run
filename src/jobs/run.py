"""Run the checked jobs of a batch folder on ComfyUI, all at the same time, and write how each job ended."""

from __future__ import annotations

import sys
import json
from typing import TYPE_CHECKING, cast
import asyncio
import textwrap
from dataclasses import asdict

import aiohttp

from .comfyui import read_url
from .prepare import read_batch
from .results import collect_results
from ..config.batch import ENDINGS, CLIENT_ID, COLOR_CODE, LOGGED_FAILURE
from ..state.errors import BatchError
from ..config.messages import SENDING, JOB_LINE, STOPPED_ALL, NOT_PREPARED, NONE_PREPARED

if TYPE_CHECKING:
    from pathlib import Path
    from collections.abc import Callable, Sequence

    from ..state.parsing import Json
    from ..state.results import JobResult


def _list_reasons(result: JobResult) -> list[str]:
    """List the message of each stop, refusal and error of a job, in that order.

    A refusal holds ComfyUI's error of a prompt it did not queue, or the errors of one node, each with its message and
    its details.

    Args:
        result: How the job ended.

    Returns:
        The messages, one for each stop, each error of a refusal, and the error.

    """
    reasons = [cast('str', stop['message']) for stop in result.stopped]
    for refusal in result.rejected:
        node_error = cast('dict[str, Json]', refusal.get('errors', {}))
        errors = cast('list[dict[str, Json]]', [refusal['error']] if 'error' in refusal else node_error['errors'])
        reasons.extend(
            ': '.join(str(part) for part in (error['message'], error['details']) if part) for error in errors
        )
    if result.error is not None:
        reasons.append(cast('str', result.error['message']))
    return reasons


def _is_failure(event: dict[str, Json], answer: dict[str, Json], count: int) -> bool:
    """Tell whether an event of the socket shows that a job of the batch failed.

    A job fails where ComfyUI refused it, which shows as the prompt starts, where ComfyUI sends an error event for a
    node of the prompt, and where a node of the job logs a failure. A logged line whose job number lies outside the
    batch comes from another batch.

    Args:
        event: One event of the socket.
        answer: ComfyUI's answer to the batch's prompt.
        count: The number of jobs in the batch.

    Returns:
        Whether the event shows that a job of the batch failed.

    """
    data = cast('dict[str, Json]', event.get('data') or {})
    kind = event.get('type')
    if kind in {'execution_start', 'execution_error'}:
        is_failed = kind == 'execution_error' or bool(answer.get('node_errors'))
        return data.get('prompt_id') == answer.get('prompt_id') and is_failed
    entries = cast('list[dict[str, Json]]', data.get('entries') or []) if kind == 'logs' else []
    failures = (LOGGED_FAILURE.search(COLOR_CODE.sub('', cast('str', entry['m']))) for entry in entries)
    return any(failed is not None and int(failed[2]) < count for failed in failures)


async def _subscribe_logs(session: aiohttp.ClientSession, url: str, *, enabled: bool) -> None:
    """Start or stop ComfyUI sending its log lines to the run's event socket.

    Args:
        session: The session of the run.
        url: The address of ComfyUI.
        enabled: Whether ComfyUI sends the lines.

    """
    async with session.patch(
        f'{url}/internal/logs/subscribe', json={'clientId': CLIENT_ID, 'enabled': enabled}
    ) as reply:
        reply.raise_for_status()


async def _read_events(
    session: aiohttp.ClientSession,
    socket: aiohttp.ClientWebSocketResponse,
    url: str,
    answer: dict[str, Json],
    count: int,
    *,
    can_fail_alone: bool,
) -> tuple[str, list[dict[str, Json]], dict[str, Json], bool]:
    """Read the events of the batch's prompt until it ends, and stop it where the batch runs all or nothing.

    ComfyUI writes the history of a prompt after the event that ends it, and then sends `executing` with no node. So
    the history is read after that, and holds every file the jobs saved. A node that blocks its outputs with a
    message gets an error event while the prompt goes on, so the run keeps each error event of the prompt, and the
    prompt ends as the last event that ends a prompt says. In a batch that runs all or nothing, the first job that
    fails, as _is_failure tells, makes the run interrupt the prompt, so every job still running stops.

    Args:
        session: The session of the run.
        socket: The event socket of the run.
        url: The address of ComfyUI.
        answer: ComfyUI's answer to the batch's prompt.
        count: The number of jobs in the batch.
        can_fail_alone: Whether a job that fails ends alone, which it does unless the batch runs all or nothing.

    Returns:
        How the prompt ended, each error event of the prompt, its history, and whether the run interrupted it.

    """
    prompt_id = answer.get('prompt_id')
    if prompt_id is None:
        return 'not queued', [], {}, False
    ending, errors, is_stopped = 'unknown', cast('list[dict[str, Json]]', []), False
    async for message in socket:
        event = cast('dict[str, Json]', json.loads(message.data)) if message.type == aiohttp.WSMsgType.TEXT else {}
        if not can_fail_alone and not is_stopped and _is_failure(event, answer, count):
            async with session.post(f'{url}/interrupt', json={'prompt_id': prompt_id}) as reply:
                reply.raise_for_status()
            is_stopped = True
        data = cast('dict[str, Json]', event.get('data') or {})
        if data.get('prompt_id') != prompt_id:
            continue
        if event.get('type') == 'execution_error':
            errors.append(data)
        if event.get('type') in ENDINGS:
            ending = ENDINGS[cast('str', event['type'])]
        elif event.get('type') == 'executing' and data.get('node') is None:
            async with session.get(f'{url}/history/{prompt_id}') as reply:
                history = cast('dict[str, Json]', await reply.json())
            return ending, errors, cast('dict[str, Json]', history.get(cast('str', prompt_id), {})), is_stopped
    return 'unknown', errors, {}, is_stopped


def merge_jobs(prompts: Sequence[dict[str, Json]]) -> dict[str, Json]:
    """Put the jobs into one prompt, each job's node IDs and links behind its number in the batch.

    Args:
        prompts: The prompt of each job, in the order of their numbers.

    Returns:
        The prompt of the batch.

    """
    merged: dict[str, Json] = {}
    for number, prompt in enumerate(prompts):
        for key, node in prompt.items():
            inputs: dict[str, Json] = {}
            for name, value in cast('dict[str, Json]', cast('dict[str, Json]', node)['inputs']).items():
                link = value if isinstance(value, list) else None
                inputs[name] = [f'{number}-{link[0]}', link[1]] if link else value
            merged[f'{number}-{key}'] = {**cast('dict[str, Json]', node), 'inputs': inputs}
    return merged


async def send_jobs(
    url: str, prompt: dict[str, Json], count: int, *, can_fail_alone: bool
) -> tuple[dict[str, Json], str, list[dict[str, Json]], dict[str, Json], bool]:
    """Send the prompt of every job of the batch at once, and wait until it ends.

    In a batch that runs all or nothing, ComfyUI also sends the run its log lines while the prompt runs, as
    _read_events reads them.

    Args:
        url: The address of ComfyUI.
        prompt: The prompt of the batch.
        count: The number of jobs in the batch.
        can_fail_alone: Whether a job that fails ends alone, which it does unless the batch runs all or nothing.

    Returns:
        ComfyUI's answer to the prompt, how the prompt ended, each error event of the prompt, its history, and whether
        the run interrupted the prompt.

    """
    socket_url = f'{url.replace("http", "ws", 1)}/ws?clientId={CLIENT_ID}'
    async with aiohttp.ClientSession() as session, session.ws_connect(socket_url) as socket:
        if not can_fail_alone:
            await _subscribe_logs(session, url, enabled=True)
        async with session.post(f'{url}/prompt', json={'prompt': prompt, 'client_id': CLIENT_ID}) as reply:
            answer = cast('dict[str, Json]', await reply.json())
        ending, errors, history, is_stopped = await _read_events(
            session, socket, url, answer, count, can_fail_alone=can_fail_alone
        )
        if not can_fail_alone:
            await _subscribe_logs(session, url, enabled=False)
    return answer, ending, errors, history, is_stopped


def format_report(results: dict[str, JobResult]) -> str:
    """Format the report of a batch, the lines that the command prints and the page shows.

    Args:
        results: How each job of the batch ended, by its name.

    Returns:
        Each job's name, its ending and how many files it saved. Under a job that did not end done, the message of each
        of its stops, refusals and errors.

    """
    lines: list[str] = []
    for name, result in results.items():
        lines.append(JOB_LINE.format(name=name, ending=result.ending, saved=len(result.saved)))
        if result.ending != 'done':
            lines.extend(textwrap.indent(reason, '  ') for reason in _list_reasons(result))
    return '\n'.join(lines)


def run_batch(folder: Path, url: str, picked: Sequence[str], report: Callable[[str], object]) -> int:
    """Send the picked jobs of a checked batch folder, or all, at the same time, as one ComfyUI prompt.

    Once the prompt ends, the run appends its line to events.jsonl, writes results.json, and reports the lines of every
    job. The log lines that ComfyUI wrote while the jobs ran are those after the last line it held before they went
    out. The run sends each job once. A job that fails ends alone, and the others go on. In a batch that runs all or
    nothing, the first job that fails makes the run stop every job still running, and the report says why.

    Args:
        folder: The batch folder, which holds batch.json and the prompt of each job.
        url: The address of ComfyUI.
        picked: The jobs to send, or none for every job of the folder.
        report: What takes the lines of the batch.

    Returns:
        The exit status: 0 when every job ended as done, and 1 otherwise.

    Raises:
        BatchError: batch.json does not fit, the folder holds no checked job, or a picked job is not checked.

    """
    can_fail_alone = read_batch(folder).get('allOrNothing') is not True
    prepared = sorted(path.name.removesuffix('.prompt.json') for path in folder.glob('*.prompt.json'))
    names = sorted(set(picked)) or prepared
    missing = sorted(set(names) - set(prepared))
    if not names:
        message = NONE_PREPARED.format(folder=folder)
        raise BatchError(message)
    if missing:
        message = NOT_PREPARED.format(jobs=', '.join(missing), folder=folder)
        raise BatchError(message)
    sys.stderr.write(SENDING.format(jobs=', '.join(names)))
    prompts = [json.loads((folder / f'{name}.prompt.json').read_text()) for name in names]
    entries = cast('list[dict[str, Json]]', read_url(f'{url}/internal/logs/raw')['entries'])
    since = cast('str', entries[-1]['t']) if entries else ''
    sent = send_jobs(url, merge_jobs(prompts), len(names), can_fail_alone=can_fail_alone)
    answer, ending, errors, history, is_stopped = asyncio.run(sent)
    entries = cast('list[dict[str, Json]]', read_url(f'{url}/internal/logs/raw')['entries'])
    logged = [COLOR_CODE.sub('', cast('str', entry['m'])) for entry in entries if cast('str', entry['t']) > since]
    with (folder / 'events.jsonl').open('a') as events:
        events.write(json.dumps({'jobs': names, 'prompt_id': answer.get('prompt_id'), 'ending': ending}) + '\n')
    results = dict(zip(names, collect_results(names, answer, ending, errors, history, logged), strict=True))
    summary = {name: asdict(result) for name, result in results.items()}
    (folder / 'results.json').write_text(json.dumps(summary, indent=2))
    report(f'{format_report(results)}\n{STOPPED_ALL}' if is_stopped else format_report(results))
    return 1 if any(result.ending != 'done' for result in results.values()) else 0
