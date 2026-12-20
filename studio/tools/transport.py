"""Direct, pinned TLS. No proxy inheritance, redirect handling or retries."""
import asyncio
import json
import socket
import ssl

from fastapi import HTTPException
import h11

from studio.policy.reads import public_address
from studio.policy import local


async def resolve(host):
    answers = await asyncio.get_running_loop().getaddrinfo(host, 443, type=socket.SOCK_STREAM)
    addresses = [public_address(answer[4][0]) for answer in answers]
    if not addresses:
        raise OSError
    return addresses[0]


async def connect(address, host):
    return await asyncio.open_connection(address, 443, ssl=ssl.create_default_context(),
                                         server_hostname=host, ssl_handshake_timeout=3)


async def fetch(host, path, header, secret, payload=None, *, method="GET", return_status=False,
                allow_local_write=False, dashboard_test=False):
    body = None
    is_local = local.matches(host)
    if method not in ("GET", "POST", "PUT", "PATCH", "DELETE"):
        raise HTTPException(403, "Unsupported request method.")
    if is_local and method != "GET" and not allow_local_write:
        raise HTTPException(403, "Local write tests must use the dashboard test path.")
    if payload is not None:
        if method == "GET":
            raise HTTPException(422, "GET requests cannot include a body.")
        if not secret and not is_local:
            raise HTTPException(403, "Missing POST credential.")
        body = json.dumps(payload, ensure_ascii=False, allow_nan=False).encode()
        if len(body) > 16384:
            raise HTTPException(413, "Body too large.")
    timeout = 90 if is_local and dashboard_test and method == "POST" else 8
    try:
        async with asyncio.timeout(timeout):
            if is_local:
                port = local.check(host, path)
                reader, writer = await asyncio.open_connection("127.0.0.1", port)
                host = f"127.0.0.1:{port}"
            else:
                address = await resolve(host)
                reader, writer = await connect(address, host)
            try:
                headers = [("Host", host), ("Accept", "application/json"), ("Connection", "close")]
                if header:
                    headers.append((header, ("Bearer " if header == "Authorization" else "") + secret))
                protocol = h11.Connection(h11.CLIENT, max_incomplete_event_size=16384)
                if body is not None:
                    headers.extend([("Content-Type", "application/json"), ("Content-Length", str(len(body)))])
                writer.write(protocol.send(h11.Request(method=method, target=path, headers=headers)))
                if body is not None:
                    writer.write(protocol.send(h11.Data(data=body)))
                writer.write(protocol.send(h11.EndOfMessage()))
                await writer.drain()
                data = bytearray()
                status_code = None
                while True:
                    event = protocol.next_event()
                    if event is h11.NEED_DATA:
                        protocol.receive_data(await reader.read(8192))
                    elif isinstance(event, h11.Response):
                        status_code = event.status_code
                        if event.status_code == 429:
                            raise HTTPException(429, "Upstream rate limit.")
                        if event.status_code in (401, 403):
                            raise HTTPException(502, f"Upstream denied access (HTTP {status_code}).")
                        success = 200 <= event.status_code < 300
                        if not success:
                            raise HTTPException(502, f"Upstream returned HTTP {status_code}.")
                        fields = dict(event.headers)
                        content_type = fields.get(b"content-type", b"").split(b";")[0].strip().lower()
                        if content_type == b"text/event-stream":
                            raise HTTPException(502, "Upstream returned an event stream. Use a non-streaming JSON response.")
                        if ((event.status_code != 204 and content_type != b"application/json")
                                or b"content-encoding" in fields):
                            raise HTTPException(502, "Expected uncompressed JSON.")
                    elif isinstance(event, h11.Data):
                        data.extend(event.data)
                        if len(data) > 65536:
                            raise HTTPException(502, "Upstream response too large.")
                    elif isinstance(event, h11.EndOfMessage):
                        result = bytes(data)
                        return (status_code, result) if return_status else result
                    else:
                        raise HTTPException(502, "Invalid upstream response.")
            finally:
                writer.close()
    except TimeoutError:
        detail = f"Upstream timed out after {timeout} seconds."
        if method != "GET":
            detail += " The request may have completed. Check the API before retrying."
        raise HTTPException(504, detail) from None
    except (OSError, ValueError, h11.ProtocolError):
        raise HTTPException(502, "Upstream connection failed.") from None
