import type { ComfyApi, ComfyApp } from '@comfyorg/comfyui-frontend-types';

import { parseErrorReply, parseStartedReply } from '#web/schema';
import { formatNoJson, formatReply, formatStarted, TEXT } from '#web/text';

/**
The local route that checks a batch on this ComfyUI and starts its run.
*/
const BATCH_ROUTE = '/batch-run/v1/batches';

/**
The header that the route takes only from the page, which a plain form or link cannot send.
*/
const CHANGE_HEADER = 'X-Batch-Run-Comfy';

/**
The status of a batch that the route started, and of one that its check refused.
*/
const STATUS = { started: 201, refused: 422 } as const;

/**
Read the text that the route's reply gives the pop-up.

@param response - The reply of the route.
@param name - The name of the batch file.
@returns The start of the batch, the message of a refusal, or the status and the text of any other reply.
*/
async function readReply(response: Response, name: string): Promise<string> {
    const text = await response.text();
    const started = response.status === STATUS.started ? parseStartedReply(text) : undefined;
    if (started) return formatStarted(name, started.jobs, started.folder);
    const refusal = response.status === STATUS.refused ? parseErrorReply(text) : undefined;
    return refusal ?? formatReply(response.status, text);
}

/**
Send a picked batch file with the prompt that the page's Run sends, and show what the route answers.

The file goes as its text, because the browser's JSON parser keeps only the last of two equal keys. The route's check
then reads the file as the command reads its own, and stops on a key that it gives twice.

@param app - The ComfyUI app.
@param api - ComfyUI's API.
@param file - The picked batch file.
*/
async function sendBatch(app: ComfyApp, api: ComfyApi, file: File): Promise<void> {
    const content = await file.text();
    try {
        JSON.parse(content);
    } catch (error) {
        showText(app, formatNoJson(file.name, error instanceof Error ? error.message : String(error)));
        return;
    }
    const converted = await app.graphToPrompt();
    const prompt: unknown = converted.output;
    const response = await api.fetchApi(BATCH_ROUTE, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', [CHANGE_HEADER]: '1' },
        body: JSON.stringify({ name: file.name, batch: content, prompt, clientId: api.clientId }),
    });
    showText(app, await readReply(response, file.name));
}

/**
Show a text in a pop-up titled Batch, which stays until the user closes it.

@param app - The ComfyUI app.
@param text - The text to show.
*/
export function showText(app: ComfyApp, text: string): void {
    app.extensionManager.toast.add({ severity: 'info', summary: TEXT.title, detail: text });
}

/**
Open a file chooser for a batch file, so the click alone sends nothing, and send the file the user picks.

@param app - The ComfyUI app.
@param api - ComfyUI's API.
*/
export function startBatch(app: ComfyApp, api: ComfyApi): void {
    const chooser = document.createElement('input');
    chooser.type = 'file';
    chooser.accept = '.json';
    chooser.addEventListener('change', () => {
        const file = chooser.files?.[0];
        if (!file) return;
        sendBatch(app, api, file).catch((error: unknown) => {
            showText(app, error instanceof Error ? error.message : String(error));
        });
    });
    chooser.click();
}
