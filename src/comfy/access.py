"""Serve the batch route only to the local ComfyUI page, and answer with safe errors and private headers."""

from http import HTTPStatus
from typing import cast
import ipaddress
from urllib.parse import SplitResult, urlsplit
from collections.abc import Callable, Awaitable

from aiohttp import web

from ..state.errors import BatchError
from ..state.results import Json
from ..config.messages import LOCAL_CONNECTION_REQUIRED
from ..config.security import (
    LOCAL_HOSTS,
    CHANGE_HEADER,
    DEFAULT_PORTS,
    PROXY_HEADERS,
    PRIVATE_HEADERS,
    CROSS_SITE_FETCHES,
    PROXY_HEADER_PREFIX,
)


def _is_local_target(request: web.Request, target: SplitResult, port: int) -> bool:
    """Match a loopback peer and a bare loopback URL, without user information or suffixes, to the server socket.

    Args:
        request: The request whose peer address and server socket are checked.
        target: The split URL the request names as its host.
        port: The effective port of that URL.

    Returns:
        Whether the peer is local, the URL is a bare local address, and the port is the socket's port.

    """
    peer = ipaddress.ip_address(request.remote or '')
    socket = request.transport.get_extra_info('sockname') if request.transport else None
    address = cast('tuple[object, ...]', socket) if isinstance(socket, tuple) else ()
    socket_port = address[1] if len(address) > 1 else None
    is_local_url = all(
        (
            target.hostname in LOCAL_HOSTS,
            target.username is None,
            target.password is None,
            not target.path,
            not target.query,
            not target.fragment,
        )
    )
    return peer.is_loopback and is_local_url and port == socket_port


def _is_same_origin(origin: str, target: SplitResult, port: int) -> bool:
    """Accept only an origin with the request's exact scheme, host, and effective port.

    Args:
        origin: The value of the Origin header.
        target: The split URL the request names as its host.
        port: The effective port of that URL.

    Returns:
        Whether the origin is a bare address with the same scheme, host, and port as the target.

    """
    source = urlsplit(origin)
    source_port = source.port or (DEFAULT_PORTS['HTTPS'] if source.scheme == 'https' else DEFAULT_PORTS['HTTP'])
    return all(
        (
            source.scheme == target.scheme,
            source.hostname == target.hostname,
            source_port == port,
            source.path in ('', '/'),
            source.username is None,
            source.password is None,
            not source.query,
            not source.fragment,
        )
    )


def _validate_local_request(request: web.Request, *, is_mutation: bool, is_multi_user: bool) -> None:
    """Reject remote peers, rebinding hosts, cross-origin requests, and unsafe writes.

    Args:
        request: The request to check.
        is_mutation: Whether the route changes the saved state.
        is_multi_user: Whether ComfyUI serves several users, which allows no changes.

    Raises:
        forbidden: The HTTP 403 error, when the request fails any of the checks.

    """
    forbidden = web.HTTPForbidden(text=LOCAL_CONNECTION_REQUIRED)
    try:
        # Private routes require a direct local connection, so they refuse proxy metadata.
        if any(
            name.lower() in PROXY_HEADERS or name.lower().startswith(PROXY_HEADER_PREFIX) for name in request.headers
        ):
            raise forbidden
        target = urlsplit(f'{request.scheme}://{request.host}')
        port = target.port or (DEFAULT_PORTS['HTTPS'] if request.secure else DEFAULT_PORTS['HTTP'])
        if not _is_local_target(request, target, port):
            raise forbidden
        origin = request.headers.get('Origin')
        if origin is not None and not _is_same_origin(origin, target, port):
            raise forbidden
        if request.headers.get('Sec-Fetch-Site') in CROSS_SITE_FETCHES:
            raise forbidden
        if is_mutation and (is_multi_user or request.headers.get(CHANGE_HEADER) != '1'):
            raise forbidden
    except ValueError:
        raise forbidden from None


def build_local_route(
    callback: Callable[[web.Request], Awaitable[dict[str, Json]]],
    *,
    is_mutation: bool,
    is_multi_user: bool,
) -> Callable[[web.Request], Awaitable[web.Response]]:
    """Wrap a route with the local checks, safe errors, and private headers.

    Args:
        callback: The route that produces the public result of a checked request.
        is_mutation: Whether the route changes the saved state.
        is_multi_user: Whether ComfyUI serves several users, which allows no changes.

    Returns:
        The handler that checks each request before it calls the route.

    """

    async def build_response(request: web.Request) -> web.Response:
        """Check the request, and return only the route's public result or a safe error.

        Args:
            request: The request that ComfyUI's server received.

        Returns:
            The JSON response with the route's result, or with an error message and its status.

        """
        try:
            _validate_local_request(request, is_mutation=is_mutation, is_multi_user=is_multi_user)
            result = await callback(request)
            return web.json_response(result, status=HTTPStatus.CREATED, headers=PRIVATE_HEADERS)
        except BatchError as error:
            message, status = str(error), HTTPStatus.UNPROCESSABLE_ENTITY
        except web.HTTPException as error:
            message, status = error.text, error.status
        return web.json_response({'error': message}, status=status, headers=PRIVATE_HEADERS)

    return build_response


__all__ = ['build_local_route']
