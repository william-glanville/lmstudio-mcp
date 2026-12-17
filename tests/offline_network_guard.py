import socket
import threading
from pathlib import Path
from typing import Any

import anyio


class OutboundNetworkBlocked(AssertionError):
    pass


def install_network_guard(
    monkeypatch: Any | None = None,
    *,
    attempt_log: str | None = None,
) -> list[str]:
    attempts: list[str] = []
    socketpair_context = threading.local()
    original_connect = socket.socket.connect
    original_connect_ex = socket.socket.connect_ex
    original_socketpair = socket.socketpair

    def reject(description: str) -> None:
        attempts.append(description)
        if attempt_log is not None:
            path = Path(attempt_log)
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("a", encoding="utf-8") as file:
                file.write("blocked outbound network attempt\n")
        raise OutboundNetworkBlocked(
            "The offline test network guard blocked an outbound request."
        )

    def blocked_socket_connect(_sock: socket.socket, _address: Any) -> None:
        if getattr(socketpair_context, "active", False):
            return original_connect(_sock, _address)
        reject("socket.connect")

    def blocked_socket_connect_ex(_sock: socket.socket, _address: Any) -> None:
        if getattr(socketpair_context, "active", False):
            return original_connect_ex(_sock, _address)
        reject("socket.connect_ex")

    def guarded_socketpair(*args: Any, **kwargs: Any) -> Any:
        was_active = getattr(socketpair_context, "active", False)
        socketpair_context.active = True
        try:
            return original_socketpair(*args, **kwargs)
        finally:
            socketpair_context.active = was_active

    def blocked_create_connection(
        _address: Any,
        *_args: Any,
        **_kwargs: Any,
    ) -> None:
        reject("socket.create_connection")

    def blocked_name_lookup(_host: Any, *_args: Any, **_kwargs: Any) -> None:
        reject("socket.getaddrinfo")

    async def blocked_anyio_connect_tcp(
        *_args: Any,
        **_kwargs: Any,
    ) -> None:
        reject("anyio.connect_tcp")

    def patch(target: Any, attribute: str, replacement: Any) -> None:
        if monkeypatch is None:
            setattr(target, attribute, replacement)
        else:
            monkeypatch.setattr(target, attribute, replacement)

    patch(socket.socket, "connect", blocked_socket_connect)
    patch(socket.socket, "connect_ex", blocked_socket_connect_ex)
    patch(socket, "socketpair", guarded_socketpair)
    patch(socket, "create_connection", blocked_create_connection)
    patch(socket, "getaddrinfo", blocked_name_lookup)
    patch(socket, "gethostbyname", blocked_name_lookup)
    patch(socket, "gethostbyname_ex", blocked_name_lookup)
    patch(anyio, "connect_tcp", blocked_anyio_connect_tcp)
    return attempts
