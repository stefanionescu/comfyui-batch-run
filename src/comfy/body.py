"""Read JSON request bodies within local size and time limits."""

import asyncio

from aiohttp import web

from ..state.parsing import Json, parse_fields
from ..config.messages import JSON_SIZE, JSON_TYPE, JSON_SYNTAX, REQUEST_TIMEOUT
from ..config.security import JSON_LIMITS, JSON_MEDIA_TYPE


async def read_body(request: web.Request, *, max_bytes: int = JSON_LIMITS['MAX_BYTES']) -> dict[str, Json]:
    """Read a JSON body within its size limit, also when the request gives no Content-Length.

    Args:
        request: The request whose body is read.
        max_bytes: The largest body size that is accepted, in bytes.

    Returns:
        The JSON object of the body.

    Raises:
        web.HTTPBadRequest: When the body is not valid UTF-8.
        web.HTTPRequestEntityTooLarge: When the body is larger than the limit.
        web.HTTPRequestTimeout: When the body does not arrive in time.
        web.HTTPUnsupportedMediaType: When the content type is not JSON.

    """
    if request.content_type != JSON_MEDIA_TYPE:
        raise web.HTTPUnsupportedMediaType(text=JSON_TYPE)
    if request.content_length is not None and request.content_length > max_bytes:
        raise web.HTTPRequestEntityTooLarge(max_size=max_bytes, actual_size=request.content_length, text=JSON_SIZE)
    content = bytearray()
    try:
        async with asyncio.timeout(JSON_LIMITS['TIMEOUT_SECONDS']):
            async for chunk in request.content.iter_chunked(JSON_LIMITS['CHUNK_BYTES']):
                content.extend(chunk)
                if len(content) > max_bytes:
                    raise web.HTTPRequestEntityTooLarge(max_size=max_bytes, actual_size=len(content), text=JSON_SIZE)
    except TimeoutError:
        raise web.HTTPRequestTimeout(text=REQUEST_TIMEOUT) from None
    try:
        return parse_fields(content.decode('utf-8'), max_bytes=max_bytes)
    except UnicodeError:
        raise web.HTTPBadRequest(text=JSON_SYNTAX) from None


__all__ = ['read_body']
