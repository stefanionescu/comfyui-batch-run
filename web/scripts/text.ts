/**
The texts that the Batch button and its pop-ups show.
*/
export const TEXT = {
    label: 'Batch',
    tooltip: 'Run the jobs of a batch file on this workflow, all at the same time',
    title: 'Batch',
} as const;

/**
Say that the picked file holds no JSON.

@param file - The name of the picked file.
@param reason - The error of the browser's JSON parser.
@returns The text of the pop-up.
*/
export function formatNoJson(file: string, reason: string): string {
    return `${file} is no JSON: ${reason}`;
}

/**
Say that the batch started, and where its results go.

@param name - The name of the batch file.
@param count - The number of its jobs.
@param folder - The batch folder, relative to ComfyUI's output folder.
@returns The text of the pop-up.
*/
export function formatStarted(name: string, count: number, folder: string): string {
    return `Batch ${name} started with ${String(count)} jobs, all at the same time. Their endings show here once they end, and results.json in ${folder} of the output folder keeps them.`;
}

/**
Show a reply that the route gives for no batch and no refusal of one.

@param status - The HTTP status code that the route answered with.
@param text - The body of the reply, as the route sent it.
@returns The text of the pop-up.
*/
export function formatReply(status: number, text: string): string {
    return `${String(status)}: ${text}`;
}
