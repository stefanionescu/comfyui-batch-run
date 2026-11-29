import * as v from 'valibot';

/**
The reply to a batch that the route checked and started: its folder in the output folder, and the number of its jobs.
*/
const startedReplySchema = v.pipe(v.string(), v.parseJson(), v.object({ folder: v.string(), jobs: v.number() }));

/**
The reply to a request that the route refused, with the message that says what to change.
*/
const errorReplySchema = v.pipe(v.string(), v.parseJson(), v.object({ error: v.string() }));

/**
Read the reply to a batch that the route started.

@param text - The untrusted text of the reply.
@returns The folder and the number of jobs, or undefined for a reply of another shape.
*/
export function parseStartedReply(text: string): { folder: string; jobs: number } | undefined {
    const result = v.safeParse(startedReplySchema, text);
    return result.success ? result.output : undefined;
}

/**
Read the message of a reply that refused a batch.

@param text - The untrusted text of the reply.
@returns The message, or undefined for a reply of another shape.
*/
export function parseErrorReply(text: string): string | undefined {
    const result = v.safeParse(errorReplySchema, text);
    return result.success ? result.output.error : undefined;
}
