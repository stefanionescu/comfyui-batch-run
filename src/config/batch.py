"""The fixed values of a batch: its groups, ComfyUI's events and log lines, and where Comfy Desktop names its port."""

import re
from pathlib import Path

# A group sends this many jobs side by side, as one ComfyUI prompt.
GROUP_SIZE = 10

# The run sends each group's prompt and opens its event socket under this ID, so ComfyUI sends it that prompt's events.
CLIENT_ID = 'batch-run'

# The events that end a ComfyUI prompt, and the ending each gives its group.
ENDINGS = {'execution_success': 'done', 'execution_error': 'error', 'execution_interrupted': 'interrupted'}

# Comfy Desktop names the port its ComfyUI listens on in the name of the one file in this folder.
PORT_LOCKS = Path.home() / 'Library/Application Support/Comfy Desktop/port-locks'

# The input type of a dynamic dropdown in ComfyUI's list of nodes, whose options each hold inputs of their own.
DYNAMIC_DROPDOWN = 'COMFY_DYNAMICCOMBO_V3'

# The terminal colors that ComfyUI's log keeps in a line.
COLOR_CODE = re.compile(r'\x1b\[[^m]*m')

# Where the log line of a failure ends and the traceback of what raised a stop starts.
TRACEBACK_START = '\nTraceback (most recent call last):'

# The log lines of a node of a group: its failures and its warnings. Each finds the node ID, the number of its job,
# and the text after the line. Each node ID of a group starts with the number of its job and a hyphen, as the run
# merges the jobs, so a node of another prompt matches neither.
LOGGED_FAILURE = re.compile(r'Node ((\d+)-\S+) failed:\n(.*)', re.DOTALL)
LOGGED_WARNINGS = re.compile(r'Node ((\d+)-\S+) warnings:\n(.*)', re.DOTALL)
