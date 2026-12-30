"""
Blocks contact with phishing sites while they are being measured.

Inside the guard the process may only open WHOIS connections (port 43), which
go to domain registries and not to the site itself. Every other connection and
every DNS lookup is refused, so a mistake elsewhere in the code cannot reach
a phishing site.
"""

import socket
from contextlib import contextmanager

WHOIS_PORT = 43


class ContactBlocked(OSError):
    """An attempt to reach something other than a WHOIS server"""


@contextmanager
def whois_only(attempts: list):
    """Refused attempts are added to `attempts`, so the caller can report them."""
    connect, connect_ex = socket.socket.connect, socket.socket.connect_ex
    lookups = {
        name: getattr(socket, name)
        for name in ("getaddrinfo", "gethostbyname", "gethostbyname_ex", "gethostbyaddr")
    }

    def refuse(target):
        attempts.append(target)
        raise ContactBlocked("Blocked while measuring phishing links")

    def guarded(original):
        def call(self, address):
            if not isinstance(address, tuple) or address[1] != WHOIS_PORT:
                refuse(address)
            return original(self, address)
        return call

    socket.socket.connect = guarded(connect)
    socket.socket.connect_ex = guarded(connect_ex)
    for name in lookups:
        setattr(socket, name, lambda host, *args, **kwargs: refuse(host))
    try:
        yield
    finally:
        socket.socket.connect, socket.socket.connect_ex = connect, connect_ex
        for name, original in lookups.items():
            setattr(socket, name, original)
