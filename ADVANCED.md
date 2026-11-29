# Advanced guide

Use this guide for the batch file, all or nothing, the command, and how each job
ends. For installation, see the [README](README.md).

## The batch file

A batch file holds `jobs`, with one entry for each job. A job maps a node title
to the inputs it sets, and each input to its value:

```json
{
  "jobs": {
    "cat": { "Prompt": { "text": "a cat asleep on a sofa" }, "Sampler": { "seed": 1 } },
    "dog": { "Prompt": { "text": "a dog asleep on a sofa" }, "Sampler": { "seed": 2 } }
  },
  "allOrNothing": true
}
```

`allOrNothing` is optional, and [All or nothing](#all-or-nothing) covers it.
Each job runs on its own copy of the workflow, which keeps every input that the
job does not set. The check names the prompt file of each job after the job, so
a job name holds no slash.

A job names a node by its title, inside a subgraph too. Give each node that a
job changes a title of its own: a title that several nodes have stops the check.
A job sets only inputs that its node has.

A list value sets the input to that list, as the page's **Run** sends one.

Some dropdowns, such as the model of a model node, hold inputs of their own for
each option. Set such an input by the name of its dropdown, a dot, and its own
name, such as `model.width`. The check stops on a pick that the node does not
list for such a dropdown. ComfyUI refuses every other value that a dropdown does
not list when the batch sends the job, and the job ends as `rejected`.

## All or nothing

By default a job that fails ends alone, and the batch goes on. With
`"allOrNothing": true`, the batch sends no group after one in which a job did not
end as `done`. Each job left ends as `not sent`, and the lines of that group say
why.

The group that holds the failure runs to its end, because its jobs run side by
side as one ComfyUI prompt. After an interrupted group, the batch sends no later
group either way.

## Run from a terminal

The command runs a batch on the ComfyUI of Comfy Desktop on macOS. It finds the
port of that ComfyUI in Comfy Desktop's port file, so start Comfy Desktop first.

1. Make a folder for the batch, such as `~/batches/animals`, and save the batch
   file there as `batch.json`.
2. In ComfyUI, mute the groups that the jobs do not need. Save the workflow with
   **Export (API)** into the same folder as `prompt.json`.
3. Open the **Terminal** of Comfy Desktop, which runs the Python of its
   installation. From the extension's folder, `custom_nodes/batch-run`, check
   every job:

    ```sh
    python batch.py prepare ~/batches/animals
    ```

    The check writes the prompt of each job into the folder, and sends nothing.

4. Send the jobs:

    ```sh
    python batch.py run ~/batches/animals
    ```

    To send some jobs only, name them after the folder, such as `cat`.

The command prints the endings of each group as the group ends. It exits with
one of these codes:

| Code  | When                                                   |
| ----- | ------------------------------------------------------ |
| `0`   | Every job ended as `done`.                             |
| `1`   | A job ended otherwise, or the batch folder stopped it. |
| `2`   | The command line is not valid.                         |
| `130` | You stopped the command with Control+C.                |

Control+C sends no later group. The group already sent runs on in ComfyUI.
`python batch.py --help` lists the commands and the endings.

## What a batch writes

The Batch button writes into a new folder, `batches/<name>-<start time>/` of
ComfyUI's output folder, where `<name>` is the name of the batch file without
`.json`. In `<name>`, each character other than a letter from A to Z, a digit,
a dot, a hyphen, or an underscore becomes a hyphen. For `my batch.json`, the
folder is `batches/my-batch-<start time>/`. The command writes into the folder
that you pass.

| File                | What it holds                                                                      |
| ------------------- | ---------------------------------------------------------------------------------- |
| `batch.json`        | The batch file.                                                                    |
| `prompt.json`       | The prompt of the workflow: what the page's **Run** sends, or the export.          |
| `<job>.prompt.json` | The prompt of one job, with the inputs it sets. The check writes it.               |
| `events.jsonl`      | One line for each group: its jobs, the ID of its ComfyUI prompt, and how it ended. |
| `results.json`      | How each job ended. The batch writes it again after each group.                    |

Each job in `results.json` holds these fields:

| Field      | What it holds                                                                                 |
| ---------- | --------------------------------------------------------------------------------------------- |
| `ending`   | How the job ended, as [How each job ends](#how-each-job-ends) lists.                          |
| `saved`    | Each file that the job saved, by its path in ComfyUI's output folder.                         |
| `warnings` | The warnings of each node of the job that logged any.                                         |
| `stopped`  | The node and the message of each failure that a node of the job logged.                       |
| `rejected` | ComfyUI's reason for each node of the job that it refused, or for a group it did not queue.   |
| `error`    | The node and the message of the job's last error event, or of the error that ended its group. |

## How each job ends

A job ends as the first of these that holds.

| Ending        | What happened                                                                                  |
| ------------- | ---------------------------------------------------------------------------------------------- |
| `rejected`    | ComfyUI refused an input of the job, or queued no group.                                       |
| `stopped`     | A node of the job logged a failure.                                                            |
| `error`       | ComfyUI sent an error event for a node of the job, or an error of another job ended the group. |
| `done`        | The group ended, and none of the above holds for the job.                                      |
| `interrupted` | The group was interrupted.                                                                     |
| `unknown`     | ComfyUI closed the connection before the group ended.                                          |
| `not sent`    | The batch sent no group that held the job.                                                     |

## Failed jobs

A job that fails goes into a later batch, in a new batch file. A batch runs each
job once. A node that waits on a service keeps its own time limit, such as a
request timeout in its pack's settings. Before a long batch, set that limit to
its longest, so a job that waits long in a queue still comes back.

## For node authors

A batch reads only what ComfyUI gives: its answer to a prompt, its events, its
history, and its log. A node ends its job in one of three ways:

- A node that raises makes ComfyUI end its whole group.
- A node that blocks its outputs with a message makes ComfyUI send an error event
  for each node below it, and the group goes on. Its job ends as `error`.
- A node that blocks its outputs with no message ends its job as `stopped` when
  it logs the line `Node <node ID> failed:` with its message on the lines after it.

A node adds warnings to its job with the line `Node <node ID> warnings:` and the
warnings on the lines after it. `<node ID>` is the ID of the running node, which
a batch starts with the number of its job and a hyphen. Any text can come before
`Node`, and a traceback after the message stays out of the result.

## Troubleshooting

| Symptom                                                          | Action                                                                               |
| ---------------------------------------------------------------- | ------------------------------------------------------------------------------------ |
| `Found <count> port files of Comfy Desktop`                      | Start Comfy Desktop, and run the command on the same machine.                        |
| `ComfyUI does not answer at <address>`                           | Start Comfy Desktop, and run the command again once its window shows a workflow.     |
| `<folder> holds no batch.json`                                   | Save the batch file into the folder as `batch.json`.                                 |
| `<path> is no JSON`                                              | Correct the JSON where the message points.                                           |
| `batch.json gives <keys> twice in one place`                     | Give each key once in its object.                                                    |
| `<path> holds <keys>, which a batch file does not take`          | Delete those keys. A batch file holds `jobs`, and `allOrNothing` for all or nothing. |
| `<path> does not hold the shape of a batch file`                 | Write one or more jobs, each an object of node titles with an object of inputs.      |
| `These jobs of <path> have a slash in their names`               | Name each of those jobs without a slash.                                             |
| `Export the workflow with Export (API) into <folder>`            | Save the workflow with **Export (API)** into the folder as `prompt.json`.            |
| `<job>: <count> nodes have the title <title>, not one`           | Give the node that the job changes a title of its own, and use it in the job.        |
| `<job>: <title> has no input <names>`                            | Use the names of the inputs that the node has.                                       |
| `<job>: <title> sets <input> to <value>, which it does not list` | Pick one of the options that the message lists.                                      |

## Update or remove

To update, replace `custom_nodes/batch-run` and restart ComfyUI.

To remove the extension, move its folder outside `custom_nodes` and restart. The
batch folders stay in ComfyUI's output folder.
