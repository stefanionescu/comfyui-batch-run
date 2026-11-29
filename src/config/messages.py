"""Every text that the check, the run, the route and the command show."""

# The check and the run of a batch stop with these.
PORT_FILES = 'Found {count} port files of Comfy Desktop in {folder}, not one. Start Comfy Desktop.'
NO_ANSWER = 'ComfyUI does not answer at {url}: {error}. Start Comfy Desktop.'
NO_BATCH = '{folder} holds no batch.json.'
BATCH_NOT_JSON = '{path} is no JSON: {error}.'
REPEATED_KEYS = 'batch.json gives {keys} twice in one place.'
UNKNOWN_KEYS = (
    '{path} holds {keys}, which a batch file does not take. A batch file holds jobs, and allOrNothing for a batch that '
    'runs all or nothing.'
)
BATCH_UNFIT = (
    '{path} does not hold the shape of a batch file: an object of one or more jobs, each an object of node titles with '
    'an object of inputs. Its allOrNothing, where it has one, is true or false.'
)
SLASHED_JOBS = 'These jobs of {path} have a slash in their names: {jobs}. Name each without one.'
PROMPT_UNFIT = (
    'Export the workflow with Export (API) into {folder} as prompt.json, with its groups muted as the batch needs them.'
)
TITLE_COUNT = '{job}: {count} nodes have the title {title}, not one.'
NO_INPUT = '{job}: {title} has no input {inputs}.'
UNLISTED_OPTION = '{where} sets {path} to {value}, which it does not list: {options}.'
NONE_PREPARED = 'Prepare the jobs in {folder} before running.'
NOT_PREPARED = 'Prepare {jobs} in {folder} before running.'

# The report of each group: a line for each job, the message of each of its stops, refusals and errors below it, and
# why the run sends none of the jobs left.
JOB_LINE = '{name}: {ending}, {saved} saved'
LEFT_INTERRUPTED = 'The group was interrupted, so the run sent no later group. These jobs end as not sent: {jobs}.'
LEFT_FAILED = (
    'A job of this group did not end done, and the batch runs all or nothing, so the run sent no later group. These '
    'jobs end as not sent: {jobs}.'
)

# The command's progress and its help.
SENDING = 'Sending {jobs}.\n'
PREPARED = 'Prepared {count} jobs in {folder}.\n'
STOPPED = 'Stopped. A group already sent keeps running in ComfyUI.\n'
COMMAND_SUMMARY = 'Run one ComfyUI workflow many times on Comfy Desktop, each job with its own inputs, 10 at a time.'
PREPARE_HELP = 'Check every job of a batch folder, and write its prompt. Sends nothing.'
PREPARE_FOLDER_HELP = 'The batch folder that holds batch.json and prompt.json.'
RUN_HELP = 'Send the prepared jobs of a batch folder, 10 at a time.'
RUN_FOLDER_HELP = 'The batch folder that holds the prepared jobs.'
JOBS_HELP = 'The jobs to send. Default: every prepared job.'
COMMAND_HELP = """\
batch.json, in the folder you pass:
  {"jobs": {"<job name>": {"<node title>": {"<input name>": <value>}}}, "allOrNothing": true}
A job sets inputs by the title a node has in the workflow, inside a subgraph too. A title that several nodes have
stops prepare, so a job cannot set those nodes. allOrNothing is optional.

prompt.json, in the same folder, is the workflow saved with Export (API), with its groups muted as the batch needs
them. A muted group stays out of every job.

prepare checks every job against the nodes that ComfyUI lists, deletes the prompts of an earlier prepare, writes one
<job name>.prompt.json per job, and sends nothing. run sends the prepared jobs in name order, 10 at a time. The jobs
of a group run side by side as one ComfyUI prompt. After each group, run writes events.jsonl and results.json, and
prints each job's ending. A job that fails ends alone, and the run goes on. With "allOrNothing": true, the run sends
no group after one in which a job did not end done. The run sends no group after one that was interrupted.

Each job ends as the first of these that holds:
  rejected   ComfyUI refused an input of the job, or queued no group.
  stopped    A node of the job wrote the log line of a failure.
  error      ComfyUI sent an error event for a node of the job.
  done, error, interrupted or unknown
             The ending of its group. unknown means that ComfyUI closed the connection first.
  not sent   The run sent no group that held the job.

Exit status: 0 when every job ends as done, 1 when a job ends otherwise or the folder failed, 2 on a usage error, 130
when stopped. A group already sent keeps running in ComfyUI.

Example:
  python batch.py prepare ~/batches/scenes
  python batch.py run ~/batches/scenes
"""

# The route answers a request that it refuses with these.
BATCH_FIELDS = 'Send name, batch, prompt and clientId, with name, batch and clientId as text.'
JSON_DEPTH = 'The request is nested too deeply.'
JSON_DUPLICATE_KEY = 'The request repeats a field name.'
JSON_MAPPING = 'Send a JSON object.'
JSON_SIZE = 'The request is too large.'
JSON_SYNTAX = 'The request is not valid JSON.'
JSON_TYPE = 'Send the request as application/json.'
JSON_VALUES = 'The request holds values JSON cannot carry.'
LOCAL_CONNECTION_REQUIRED = 'A batch requires a local, same-origin ComfyUI connection.'
REQUEST_TIMEOUT = 'The request took too long to arrive.'
