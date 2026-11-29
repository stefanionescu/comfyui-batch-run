"""How each job of a group ended, read from ComfyUI's answer to the group, its events, its history, and its log."""

from __future__ import annotations

from typing import TYPE_CHECKING, cast

from ..config.batch import LOGGED_FAILURE, LOGGED_WARNINGS, TRACEBACK_START
from ..state.results import JobResult

if TYPE_CHECKING:
    from ..state.parsing import Json


def _read_logged(results: list[JobResult], text: str) -> None:
    """Add a log line to the job whose node wrote it: the warnings of a node, or its failures.

    A line whose job number lies outside the group comes from another batch, and adds nothing.

    Args:
        results: The results of the group's jobs, in the order of their numbers.
        text: One line of ComfyUI's log, without its terminal colors.

    """
    warned, failed = LOGGED_WARNINGS.search(text), LOGGED_FAILURE.search(text)
    if warned is not None and int(warned[2]) < len(results):
        results[int(warned[2])].warnings.append(warned[3].strip())
    if failed is not None and int(failed[2]) < len(results):
        message = failed[3].split(TRACEBACK_START, 1)[0].strip()
        results[int(failed[2])].stopped.append({'node': failed[1], 'message': message})


def _read_rejections(results: list[JobResult], answer: dict[str, Json]) -> None:
    """Add ComfyUI's refusal to each job it concerns, from its answer to the group's prompt.

    A group that ComfyUI did not queue gives its error to every job. Each node that the input check refused gives its
    errors to the job of the node.

    Args:
        results: The results of the group's jobs, in the order of their numbers.
        answer: ComfyUI's answer to the group's prompt.

    """
    if 'error' in answer:
        for result in results:
            result.rejected.append({'error': answer['error']})
    for key, node_error in cast('dict[str, Json]', answer.get('node_errors') or {}).items():
        results[int(key.split('-', 1)[0])].rejected.append({'node': key, 'errors': node_error})


def _read_saved(results: list[JobResult], history: dict[str, Json]) -> None:
    """Add each file that the group's history lists to the job whose node saved it in ComfyUI's output folder.

    A node lists its files by kind, such as images or videos, and the run takes every item of type output.

    Args:
        results: The results of the group's jobs, in the order of their numbers.
        history: ComfyUI's history of the group's prompt.

    """
    for key, output in cast('dict[str, dict[str, Json]]', history.get('outputs', {})).items():
        items = [item for kept in output.values() if isinstance(kept, list) for item in kept if isinstance(item, dict)]
        results[int(key.split('-', 1)[0])].saved.extend(
            f'{item["subfolder"]}/{item["filename"]}'.lstrip('/') for item in items if item.get('type') == 'output'
        )


def collect_results(
    names: list[str],
    answer: dict[str, Json],
    ending: str,
    errors: list[dict[str, Json]],
    history: dict[str, Json],
    logged: list[str],
) -> list[JobResult]:
    """Give each job of a group its result, by the number its node IDs start with.

    A job ends as the first of these that holds. A job that ComfyUI refused ends as rejected, with ComfyUI's reason,
    and so does every job of a group that ComfyUI did not queue. A job whose log holds a failure of a node, its stop or
    an item that the next Run makes again, ends as stopped, with its message. A job with a node that ComfyUI sent an
    error event for ends as error, with that node and its message. Every other job ends as its group did, and a group
    that an error ended gives each job the node and the message of that error, its last error event. The jobs that the
    run did not send end as not sent, as a group with no answer, event, history or log line.

    Args:
        names: The names of the group's jobs, in the order of their numbers.
        answer: ComfyUI's answer to the group's prompt.
        ending: How the group ended, or not sent for the jobs that the run did not send.
        errors: Each error event of the group's prompt, in the order ComfyUI sent them.
        history: ComfyUI's history of the group's prompt, which lists the files its nodes saved.
        logged: The lines that ComfyUI's log gained while the group ran, without their terminal colors.

    Returns:
        The result of each job, in the order of the names.

    """
    ended_by = errors[-1] if ending == 'error' else None
    error = {'node': ended_by['node_id'], 'message': ended_by['exception_message']} if ended_by else None
    results = [JobResult(ending, error=error) for _ in names]
    for event in errors:
        result = results[int(cast('str', event['node_id']).split('-', 1)[0])]
        result.ending, result.error = 'error', {'node': event['node_id'], 'message': event['exception_message']}
    _read_rejections(results, answer)
    _read_saved(results, history)
    for text in logged:
        _read_logged(results, text)
    for result in results:
        if result.rejected:
            result.ending = 'rejected'
        elif result.stopped:
            result.ending = 'stopped'
    return results
