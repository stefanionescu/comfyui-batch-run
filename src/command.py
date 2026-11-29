"""The terminal program of a batch: check a batch folder, then run its jobs on Comfy Desktop's ComfyUI."""

from __future__ import annotations

import sys
from typing import TYPE_CHECKING, cast
from pathlib import Path
import tomllib
import argparse

from .jobs.run import run_batch
from .jobs.comfyui import read_port
from .jobs.prepare import prepare_batch
from .state.errors import BatchError
from .config.messages import (
    STOPPED,
    PREPARED,
    RUN_HELP,
    JOBS_HELP,
    COMMAND_HELP,
    PREPARE_HELP,
    COMMAND_SUMMARY,
    RUN_FOLDER_HELP,
    PREPARE_FOLDER_HELP,
)

if TYPE_CHECKING:
    from collections.abc import Sequence


def build_parser() -> argparse.ArgumentParser:
    """Build the command line: prepare and run, each on a batch folder.

    Returns:
        The parser, whose version is the one of pyproject.toml.

    """
    pyproject = tomllib.loads((Path(__file__).resolve().parents[1] / 'pyproject.toml').read_text())
    parser = argparse.ArgumentParser(
        prog='python batch.py',
        description=COMMAND_SUMMARY,
        epilog=COMMAND_HELP,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument('--version', action='version', version=pyproject['project']['version'])
    commands = parser.add_subparsers(dest='command', required=True)
    prepare = commands.add_parser('prepare', help=PREPARE_HELP)
    prepare.add_argument('folder', type=Path, help=PREPARE_FOLDER_HELP)
    run = commands.add_parser('run', help=RUN_HELP)
    run.add_argument('folder', type=Path, help=RUN_FOLDER_HELP)
    run.add_argument('jobs', nargs='*', help=JOBS_HELP)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Check or run one batch folder on the ComfyUI of Comfy Desktop, and print the lines of its jobs.

    Args:
        argv: The arguments, or none for those of the command line.

    Returns:
        The exit status: 0 when every job ends as done, 1 when a job ends otherwise or the folder failed, and 130 when
        stopped. argparse exits with 2 on a usage error.

    """
    arguments = build_parser().parse_args(argv)
    folder = cast('Path', arguments.folder).resolve()
    try:
        url = f'http://127.0.0.1:{read_port()}'
        if arguments.command == 'prepare':
            sys.stderr.write(PREPARED.format(count=prepare_batch(folder, url), folder=folder))
            return 0
        return run_batch(folder, url, cast('list[str]', arguments.jobs), lambda text: sys.stdout.write(f'{text}\n'))
    except BatchError as error:
        sys.stderr.write(f'{error}\n')
        return 1
    except KeyboardInterrupt:
        sys.stderr.write(STOPPED)
        return 130
