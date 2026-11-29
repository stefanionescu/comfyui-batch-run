"""The local batch route: its address, the requests it accepts, and the replies it sends."""

# The local route of the Batch button.
ROUTES = {'BATCHES': '/batch-run/v1/batches'}

# A private route answers only a direct connection to one of these loopback hosts.
LOCAL_HOSTS = ('localhost', '127.0.0.1', '::1')

# The port a URL without one uses, for checking that a request comes to the server's own port.
DEFAULT_PORTS = {
    'HTTP': 80,
    'HTTPS': 443,
}

# Proxy metadata means the connection is not direct, so the route refuses a request that carries it.
PROXY_HEADERS = ('forwarded', 'x-real-ip')

# Every header under this prefix is proxy metadata too.
PROXY_HEADER_PREFIX = 'x-forwarded-'

# A fetch from another site is not the Batch button, so the route refuses a change it sends.
CROSS_SITE_FETCHES = ('cross-site', 'same-site')

# The Batch button sends this header with every batch, which a plain form or link cannot.
CHANGE_HEADER = 'X-Batch-Run-Comfy'

# Every reply is JSON.
JSON_MEDIA_TYPE = 'application/json'

# Browsers neither cache a reply nor reinterpret its type.
PRIVATE_HEADERS = {'Cache-Control': 'no-store', 'X-Content-Type-Options': 'nosniff'}

# The route reads a request of at most this size and depth, in chunks, within this time.
JSON_LIMITS = {
    'MAX_BYTES': 1_048_576,
    'MAX_DEPTH': 16,
    'CHUNK_BYTES': 1024,
    'TIMEOUT_SECONDS': 5,
}

__all__ = [
    'CHANGE_HEADER',
    'CROSS_SITE_FETCHES',
    'DEFAULT_PORTS',
    'JSON_LIMITS',
    'JSON_MEDIA_TYPE',
    'LOCAL_HOSTS',
    'PRIVATE_HEADERS',
    'PROXY_HEADERS',
    'PROXY_HEADER_PREFIX',
    'ROUTES',
]
