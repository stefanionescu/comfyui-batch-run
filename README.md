# ![comfyui-batch-run: a ComfyUI extension that runs one workflow many times](docs/images/brand/banner.svg)

[![ComfyUI 0.37.2 or later](docs/images/badges/comfyui.svg)](#requirements)
[![Frontend 1.52.7 or later](docs/images/badges/frontend.svg)](#requirements)
[![Python 3.12 or later](docs/images/badges/python.svg)](#requirements)
[![MIT license](docs/images/badges/license.svg)](LICENSE.md)

Run one ComfyUI workflow many times, each job with its own inputs, 10 jobs at a time.

## Requirements

- Python 3.12 or later.
- ComfyUI 0.37.2 or later, with frontend 1.52.7 or later.
- Comfy Desktop on macOS, for the command that runs a batch from a terminal.

A job costs what one Run of its workflow costs.

## Install

Stop ComfyUI. From its `custom_nodes` folder, clone the extension:

```sh
git clone https://github.com/stefanionescu/comfyui-batch-run.git batch-run
```

In Comfy Desktop, use **Manage > About > Location** to find the installation's
`ComfyUI` folder.

Restart ComfyUI and reload its window. A supported ComfyUI installation supplies the packages this extension needs.

## First run

1. Open the workflow, and give each node that a job changes a title of its own,
   such as `Prompt` for a text prompt node and `Sampler` for a sampler.
2. Save a batch file, such as `animals.json`. Each job maps a node title to the
   inputs it sets:

    ```json
    {
      "jobs": {
        "cat": { "Prompt": { "text": "a cat asleep on a sofa" }, "Sampler": { "seed": 1 } },
        "dog": { "Prompt": { "text": "a dog asleep on a sofa" }, "Sampler": { "seed": 2 } }
      }
    }
    ```

3. Mute the groups that the jobs do not need. A muted group stays out of every
   job.
4. Select **Batch** beside **Run**, and pick the batch file.
5. Each group of up to 10 jobs shows its endings in a pop-up. `results.json` in
   `batches/animals-<start time>/` of ComfyUI's output folder keeps them all.

By default a job that fails ends alone, and the batch goes on. The
[advanced guide](ADVANCED.md) covers all or nothing, the command, and how each
job ends.

## Troubleshooting

| Problem                             | What to check                                |
| ----------------------------------- | -------------------------------------------- |
| No **Batch** beside **Run**         | Reload the window.                           |
| A title matches no node, or several | Give that node a title of its own.           |
| A job ends as `rejected`            | Read ComfyUI's reason in `results.json`.     |
| The command finds no port file      | Start Comfy Desktop.                         |
| The batch stops after one group     | Its batch file holds `"allOrNothing": true`. |

See the [advanced guide](ADVANCED.md#troubleshooting) for every message of the
check.

## License

[MIT](LICENSE.md).
