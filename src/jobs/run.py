"""Run the checked jobs of a batch folder on ComfyUI, 10 at a time, and write how each job ended."""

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
from ..config.batch import ENDINGS, CLIENT_ID, COLOR_CODE, GROUP_SIZE
from ..state.errors import BatchError
from ..config.messages import SENDING, JOB_LINE, LEFT_FAILED, NOT_PREPARED, NONE_PREPARED, LEFT_INTERRUPTED

if TYPE_CHECKING:
    from pathlib import Path
    from collections.abc import Callable, Sequence

    from ..state.parsing import Json
    from ..state.results import JobResult


def _list_reasons(result: JobResult) -> list[str]:
    """List the message of each stop, refusal and error of a job, in that order.

    A refusal holds ComfyUI's error of a group it did not queue, or the errors of one node, each with its message and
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


def _run_group(folder: Path, url: str, group: list[str]) -> tuple[str, dict[str, JobResult]]:
    """Send one group, wait until it ends, and append its line to events.jsonl.

    The log lines that ComfyUI wrote while the group ran are those after the last line it held before the group went
    out.

    Args:
        folder: The batch folder, which holds the prompt of each job.
        url: The address of ComfyUI.
        group: The names of the group's jobs.

    Returns:
        How the group ended, and how each of its jobs ended.

    """
    sys.stderr.write(SENDING.format(jobs=', '.join(group)))
    prompts = [json.loads((folder / f'{name}.prompt.json').read_text()) for name in group]
    entries = cast('list[dict[str, Json]]', read_url(f'{url}/internal/logs/raw')['entries'])
    since = cast('str', entries[-1]['t']) if entries else ''
    answer, ending, errors, history = asyncio.run(send_group(url, merge_jobs(prompts)))
    entries = cast('list[dict[str, Json]]', read_url(f'{url}/internal/logs/raw')['entries'])
    logged = [COLOR_CODE.sub('', cast('str', entry['m'])) for entry in entries if cast('str', entry['t']) > since]
    with (folder / 'events.jsonl').open('a') as events:
        events.write(json.dumps({'jobs': group, 'prompt_id': answer.get('prompt_id'), 'ending': ending}) + '\n')
    return ending, dict(zip(group, collect_results(group, answer, ending, errors, history, logged), strict=True))


def _select_stop(
    ending: str, collected: dict[str, JobResult], left: Sequence[str], *, can_fail_alone: bool
) -> str | None:
    """Select why the run sends none of the jobs left, or none when it goes on.

    The run sends no later group after a group that was interrupted, or, in a batch that runs all or nothing, after a
    group in which a job did not end done.

    Args:
        ending: How the group ended.
        collected: How each job of the group ended.
        left: The jobs that no group has held yet.
        can_fail_alone: Whether a job that fails ends alone, which it does unless the batch runs all or nothing.

    Returns:
        The line of the report that says why each job left ends as not sent, or none when the run goes on.

    """
    if not left:
        return None
    if ending == 'interrupted':
        return LEFT_INTERRUPTED.format(jobs=', '.join(left))
    if not can_fail_alone and any(result.ending != 'done' for result in collected.values()):
        return LEFT_FAILED.format(jobs=', '.join(left))
    return None


def merge_jobs(prompts: Sequence[dict[str, Json]]) -> dict[str, Json]:
    """Put the jobs into one prompt, each job's node IDs and links behind its number in the group.

    Args:
        prompts: The prompt of each job, in the order of their numbers.

    Returns:
        The prompt of the group.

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


async def send_group(
    url: str, prompt: dict[str, Json]
) -> tuple[dict[str, Json], str, list[dict[str, Json]], dict[str, Json]]:
    """Send one group's prompt and wait until it ends.

    ComfyUI writes the history of a prompt after the event that ends it, and then sends `executing` with no node. So
    the history is read after that, and holds every file the group saved. A node that blocks its outputs with a
    message gets an error event while the group goes on, so the run keeps each error event of the prompt, and the
    group ends as the last event that ends a prompt says.

    Args:
        url: The address of ComfyUI.
        prompt: The prompt of the group.

    Returns:
        ComfyUI's answer to the prompt, how the group ended, each error event of the prompt, and its history.

    """
    socket_url = f'{url.replace("http", "ws", 1)}/ws?clientId={CLIENT_ID}'
    async with aiohttp.ClientSession() as session, session.ws_connect(socket_url) as socket:
        async with session.post(f'{url}/prompt', json={'prompt': prompt, 'client_id': CLIENT_ID}) as reply:
            answer = cast('dict[str, Json]', await reply.json())
        prompt_id = answer.get('prompt_id')
        if prompt_id is None:
            return answer, 'not queued', [], {}
        ending, errors = 'unknown', cast('list[dict[str, Json]]', [])
        async for message in socket:
            event = cast('dict[str, Json]', json.loads(message.data)) if message.type == aiohttp.WSMsgType.TEXT else {}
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
                return answer, ending, errors, cast('dict[str, Json]', history.get(cast('str', prompt_id), {}))
    return answer, 'unknown', errors, {}


def format_group(results: dict[str, JobResult]) -> str:
    """Format the report of a group, the lines that the command prints and the page shows.

    Args:
        results: How each job of the group ended, by its name.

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
    """Send the picked jobs of a checked batch folder, or all, in name order, 10 at a time.

    After each group the run writes results.json again and reports the group's lines, so a run that stops, or that you
    stop, keeps the results of each group that ended. The run sends each job once. When it sends no later group, each
    job left ends as not sent, and the report says why.

    Args:
        folder: The batch folder, which holds batch.json and the prompt of each job.
        url: The address of ComfyUI.
        picked: The jobs to send, or none for every job of the folder.
        report: What takes the lines of each group.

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
    results: dict[str, JobResult] = {}
    for start in range(0, len(names), GROUP_SIZE):
        left = names[start + GROUP_SIZE :]
        ending, collected = _run_group(folder, url, names[start : start + GROUP_SIZE])
        results.update(collected)
        stop = _select_stop(ending, collected, left, can_fail_alone=can_fail_alone)
        if stop is not None:
            results.update(zip(left, collect_results(left, {}, 'not sent', [], {}, []), strict=True))
        summary = {name: asdict(result) for name, result in results.items()}
        (folder / 'results.json').write_text(json.dumps(summary, indent=2))
        report(format_group(collected) if stop is None else f'{format_group(collected)}\n{stop}')
        if stop is not None:
            break
    return 1 if any(result.ending != 'done' for result in results.values()) else 0
