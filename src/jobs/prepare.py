"""Check a batch folder against ComfyUI's list of nodes, and write each job's prompt, sending nothing."""

from __future__ import annotations

import json
from typing import TYPE_CHECKING, cast

from .comfyui import read_url
from ..config.batch import DYNAMIC_DROPDOWN
from ..state.errors import BatchError
from ..config.messages import (
    NO_BATCH,
    NO_INPUT,
    BATCH_UNFIT,
    TITLE_COUNT,
    PROMPT_UNFIT,
    SLASHED_JOBS,
    UNKNOWN_KEYS,
    REPEATED_KEYS,
    BATCH_NOT_JSON,
    UNLISTED_OPTION,
)

if TYPE_CHECKING:
    from pathlib import Path

    from ..state.results import Json

# The keys that a batch file holds: its jobs, and whether it runs all or nothing.
_BATCH_KEYS = frozenset({'jobs', 'allOrNothing'})


def _assert_option(declared: dict[str, Json], key: str, chosen: dict[str, Json], where: str) -> None:
    """Stop on a pick of a dynamic dropdown, such as the model of a model node, that names none of its options.

    ComfyUI's own check refuses every other value that a dropdown does not list when the run sends the job. It leaves
    out a dynamic dropdown whose pick names no option, and the node runs without it. An input inside an option has the
    name of its dropdown before its own, joined by a dot, as the prompt has it, so each dynamic dropdown on that path is
    held too.

    Args:
        declared: The inputs that ComfyUI lists for the node.
        key: The input that the job sets.
        chosen: Every input of the node, with the values that the job sets.
        where: The job and the node title, which the message names.

    Raises:
        BatchError: A pick names none of the options. The message names where the job sets it, and the options.

    """
    names = key.split('.')
    for depth, name in enumerate(names):
        inputs = {
            **cast('dict[str, Json]', declared.get('required', {})),
            **cast('dict[str, Json]', declared.get('optional', {})),
        }
        kind, *settings = cast('list[Json]', inputs.get(name, ['']))
        if kind != DYNAMIC_DROPDOWN:
            return
        options = cast('list[dict[str, Json]]', cast('dict[str, Json]', settings[0])['options'])
        keys = [option['key'] for option in options]
        path = '.'.join(names[: depth + 1])
        if chosen[path] not in keys:
            message = UNLISTED_OPTION.format(
                where=where, path=path, value=chosen[path], options=', '.join(map(str, keys))
            )
            raise BatchError(message)
        declared = cast('dict[str, Json]', options[keys.index(chosen[path])]['inputs'])


def _fits_prompt(prompt: object) -> bool:
    """Tell whether prompt.json holds the shape of an Export (API) of a workflow.

    Args:
        prompt: The value that prompt.json holds.

    Returns:
        Whether it is an object of nodes, each with its type, its inputs and a title.

    """
    if not isinstance(prompt, dict):
        return False
    nodes = cast('dict[str, object]', prompt).values()
    return all(
        isinstance(node, dict)
        and isinstance(cast('dict[str, object]', node).get('class_type'), str)
        and isinstance(cast('dict[str, object]', node).get('inputs'), dict)
        and isinstance(meta := cast('dict[str, object]', node).get('_meta'), dict)
        and isinstance(cast('dict[str, object]', meta).get('title'), str)
        for node in nodes
    )


def build_unique_mapping(pairs: list[tuple[str, Json]]) -> dict[str, Json]:
    """Build one object of batch.json, stopping on a key it gives twice, such as a job's title or input.

    Args:
        pairs: The keys and values of one object, in the order batch.json gives them.

    Returns:
        The object with every key once.

    Raises:
        BatchError: A key appears twice in one object.

    """
    names = [name for name, _ in pairs]
    repeated = sorted({name for name in names if names.count(name) > 1})
    if repeated:
        message = REPEATED_KEYS.format(keys=', '.join(repeated))
        raise BatchError(message)
    return dict(pairs)


def read_batch(folder: Path) -> dict[str, Json]:
    """Read a batch folder's batch.json as UTF-8, and hold it to the shape of a batch file.

    Args:
        folder: The batch folder.

    Returns:
        The batch: its jobs, and allOrNothing where it holds it.

    Raises:
        BatchError: The folder holds no batch.json, or it is no JSON, or it holds a key twice in one object or a key
            that a batch file does not take. Or it holds no job, or a job is no object of objects, or allOrNothing is
            not true or false. Or the name of a job holds a slash, so it names no prompt file in the folder.

    """
    path = folder / 'batch.json'
    if not path.is_file():
        message = NO_BATCH.format(folder=folder)
        raise BatchError(message)
    try:
        batch = cast('object', json.loads(path.read_text(encoding='utf-8'), object_pairs_hook=build_unique_mapping))
    except json.JSONDecodeError as error:
        message = BATCH_NOT_JSON.format(path=path, error=error)
        raise BatchError(message) from error
    if isinstance(batch, dict) and (unknown := sorted(set(cast('dict[str, Json]', batch)) - _BATCH_KEYS)):
        message = UNKNOWN_KEYS.format(path=path, keys=', '.join(unknown))
        raise BatchError(message)
    fields = cast('dict[str, Json]', batch) if isinstance(batch, dict) else {}
    jobs = fields.get('jobs')
    # A batch of no job sends no prompt and writes no results.json, so it stops here. Each job is an object of node
    # titles, and each title an object of inputs.
    if not (
        isinstance(jobs, dict)
        and jobs
        and isinstance(fields.get('allOrNothing', False), bool)
        and all(
            isinstance(job, dict) and all(isinstance(inputs, dict) for inputs in job.values()) for job in jobs.values()
        )
    ):
        message = BATCH_UNFIT.format(path=path)
        raise BatchError(message)
    slashed = sorted(name for name in jobs if '/' in name)
    if slashed:
        message = SLASHED_JOBS.format(path=path, jobs=', '.join(slashed))
        raise BatchError(message)
    return fields


def read_prompt(folder: Path) -> dict[str, dict[str, Json]]:
    """Read a batch folder's prompt.json, the Export (API) of its workflow, and hold it to the shape of one.

    Args:
        folder: The batch folder.

    Returns:
        The prompt: each node by its ID.

    Raises:
        BatchError: The folder holds no prompt.json, or it is no JSON, or it is no object of nodes, each with its type,
            its inputs and a title.

    """
    message = PROMPT_UNFIT.format(folder=folder)
    try:
        prompt = cast('object', json.loads((folder / 'prompt.json').read_text()))
    except (OSError, ValueError) as error:
        raise BatchError(message) from error
    if not _fits_prompt(prompt):
        raise BatchError(message)
    return cast('dict[str, dict[str, Json]]', prompt)


def set_job_inputs(
    prompt: dict[str, dict[str, Json]], job: str, inputs: dict[str, Json], listed: dict[str, Json]
) -> None:
    """Set a job's inputs on its copy of the prompt, each node named by its title among the nodes that ComfyUI lists.

    Each pick set on a dynamic dropdown is held against the options that ComfyUI lists for that node. A node that
    ComfyUI does not list, such as one of a pack that is not installed, has no options to hold, so it matches no
    title. A list value goes as ComfyUI's wrapped value, as the page's Run writes one, so ComfyUI reads it as a value,
    not a link.

    Args:
        prompt: The job's own copy of the prompt.
        job: The name of the job, which a message names.
        inputs: The inputs that the job sets, by node title.
        listed: ComfyUI's list of nodes.

    Raises:
        BatchError: A title matches no node that ComfyUI lists or several, or names an input the node does not have.
            Or a pick set on a dynamic dropdown names none of its options.

    """
    for title, values in inputs.items():
        found = [
            node
            for node in prompt.values()
            if node['class_type'] in listed and cast('dict[str, Json]', node['_meta'])['title'] == title
        ]
        if len(found) != 1:
            message = TITLE_COUNT.format(job=job, count=len(found), title=title)
            raise BatchError(message)
        node_inputs = cast('dict[str, Json]', found[0]['inputs'])
        settings = cast('dict[str, Json]', values)
        unknown = sorted(set(settings) - set(node_inputs))
        if unknown:
            message = NO_INPUT.format(job=job, title=title, inputs=', '.join(unknown))
            raise BatchError(message)
        declared = cast(
            'dict[str, Json]', cast('dict[str, Json]', listed[cast('str', found[0]['class_type'])])['input']
        )
        chosen = {**node_inputs, **settings}
        for key, value in settings.items():
            _assert_option(declared, key, chosen, f'{job}: {title}')
            node_inputs[key] = {'__value__': value} if isinstance(value, list) else value


def prepare_batch(folder: Path, url: str) -> int:
    """Check every job of a batch folder before writing any, then write each job's prompt.

    The prompts that an earlier check wrote go first, because a run that names no job sends every prompt of the
    folder. So a job that left batch.json leaves no prompt behind, and neither does a check that stops. A BatchError
    stops the check where batch.json or prompt.json does not fit, or where a job or ComfyUI refuses.

    Args:
        folder: The batch folder, which holds batch.json and prompt.json.
        url: The address of ComfyUI.

    Returns:
        The number of jobs.

    """
    batch = read_batch(folder)
    for path in folder.glob('*.prompt.json'):
        path.unlink()
    prompt = read_prompt(folder)
    listed = read_url(f'{url}/object_info')
    jobs: dict[str, dict[str, dict[str, Json]]] = {}
    for name, inputs in cast('dict[str, dict[str, Json]]', batch['jobs']).items():
        jobs[name] = json.loads(json.dumps(prompt))
        set_job_inputs(jobs[name], name, inputs, listed)
    for name, job in jobs.items():
        (folder / f'{name}.prompt.json').write_text(json.dumps(job, indent=2))
    return len(jobs)
