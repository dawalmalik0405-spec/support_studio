"""Direct, pinned TLS. No proxy inheritance, redirect handling or retries."""
import asyncio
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


async def fetch(host, path, header, secret):
    try:
        async with asyncio.timeout(8):
            if local.matches(host):
                port = local.check(host, path)
                if header or secret:
                    raise HTTPException(403, "Credentials are forbidden for local tests.")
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
                writer.write(protocol.send(h11.Request(method="GET", target=path, headers=headers)))
                writer.write(protocol.send(h11.EndOfMessage()))
                await writer.drain()
                data = bytearray()
                while True:
                    event = protocol.next_event()
                    if event is h11.NEED_DATA:
                        protocol.receive_data(await reader.read(8192))
                    elif isinstance(event, h11.Response):
                        if event.status_code == 429:
                            raise HTTPException(429, "Upstream rate limit.")
                        if event.status_code in (401, 403):
                            raise HTTPException(502, "Upstream denied access.")
                        if event.status_code != 200:
                            raise HTTPException(502, "Unexpected upstream status.")
                        fields = dict(event.headers)
                        if (fields.get(b"content-type", b"").split(b";")[0].strip().lower() != b"application/json"
                                or b"content-encoding" in fields):
                            raise HTTPException(502, "Expected uncompressed JSON.")
                    elif isinstance(event, h11.Data):
                        data.extend(event.data)
                        if len(data) > 65536:
                            raise HTTPException(502, "Upstream response too large.")
                    elif isinstance(event, h11.EndOfMessage):
                        return bytes(data)
                    else:
                        raise HTTPException(502, "Invalid upstream response.")
            finally:
                writer.close()
    except TimeoutError:
        raise HTTPException(504, "Upstream timed out.") from None
    except (OSError, ValueError, h11.ProtocolError):
        raise HTTPException(502, "Upstream connection failed.") from None
