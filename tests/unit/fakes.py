"""
A fake Streamlabs Desktop, so SlobsConnection can be tested offline.

FakeWebSocket stands in for _SlobsWebSocket. It records each command sent
and answers it with the messages a responder function returns. Use the
helpers below to build those messages.
"""

import asyncio
import queue
from contextlib import asynccontextmanager
from unittest.mock import patch

from pyslobs.config import ConnectionConfig
from pyslobs.connection import SlobsConnection


def result(value):
    """An immediate reply to a command."""
    return {"result": value}


def error(message):
    """An immediate error reply to a command."""
    return {"error": message}


def promise(resource_id, data=None, rejected=False, deliver=True):
    """
    A "promise pending" reply, followed (if deliver) by the event that
    resolves or rejects it.
    """
    messages = [
        result(
            {"_type": "SUBSCRIPTION", "emitter": "PROMISE", "resourceId": resource_id}
        )
    ]
    if deliver:
        messages.append(
            {
                "id": None,
                "result": {
                    "_type": "EVENT",
                    "emitter": "PROMISE",
                    "resourceId": resource_id,
                    "data": data,
                    "isRejected": rejected,
                },
            }
        )
    return messages


class FakeWebSocket:
    """
    responder(method, params) returns one message or a list of them.
    Messages without an "id" key get the command's message id.
    """

    POLL_SECONDS = 0.02

    def __init__(self, responder):
        self.responder = responder
        self.sent = []  # (method, params) for each command sent.
        self._incoming = queue.Queue()
        self._alive = True

    def is_alive(self):
        return self._alive

    def close(self):
        self._alive = False

    def send_message(self, message_id, method, params):
        self.sent.append((method, params))
        messages = self.responder(method, params)
        if isinstance(messages, dict):
            messages = [messages]
        for message in messages:
            message = dict(message)
            message.setdefault("id", message_id)
            self._incoming.put(message)

    def receive_message(self):
        # Poll, so the pump notices when the socket is closed.
        while self._alive:
            try:
                return self._incoming.get(timeout=self.POLL_SECONDS)
            except queue.Empty:
                pass
        return None


@asynccontextmanager
async def connected(responder, timeout=1.0):
    """
    Yield (connection, fake) with background processing running; close
    both afterwards.
    """
    fake = FakeWebSocket(responder)
    with patch("pyslobs.connection._SlobsWebSocket", lambda *args, **kwargs: fake):
        connection = SlobsConnection(ConnectionConfig(token="fake"))
    connection.TIMEOUT = timeout
    pump = asyncio.create_task(connection.background_processing())
    try:
        yield connection, fake
    finally:
        connection.close()
        await asyncio.wait_for(pump, timeout=1)


def busy():
    """Streamlabs Desktop's "API server is busy" error. It has no id."""
    return {
        "id": None,
        "error": {"code": -32603, "message": "API server is busy. Try again later"},
    }
