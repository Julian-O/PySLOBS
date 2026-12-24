import asyncio
import json
import time
import warnings
from unittest.mock import patch

import pytest

from fakes import busy, connected, error, promise, result
from pyslobs.config import ConnectionConfig
from pyslobs.connection import (
    BusyError,
    ConnectionClosedError,
    ProtocolError,
    _SlobsWebSocket,
)


def test_immediate_result_is_returned():
    async def body():
        async with connected(lambda method, params: result({"ok": 1})) as (
            connection,
            fake,
        ):
            assert await connection.command("getModel", {"resource": "X"}) == {"ok": 1}
            assert fake.sent == [("getModel", {"resource": "X"})]

    asyncio.run(body())


def test_a_command_raises_no_deprecation_warning():
    # asyncio.iscoroutinefunction is deprecated from Python 3.14 (removed
    # in 3.16); command() used it. Only fails on 3.14 or later.
    async def body():
        async with connected(lambda method, params: result(None)) as (connection, _):
            with warnings.catch_warnings():
                warnings.simplefilter("error", DeprecationWarning)
                await connection.command("x", {})

    asyncio.run(body())


def test_immediate_error_raises():
    async def body():
        async with connected(lambda method, params: error("bad")) as (connection, _):
            with pytest.raises(ProtocolError):
                await connection.command("x", {})

    asyncio.run(body())


def test_resolved_promise_returns_its_data():
    async def body():
        async with connected(lambda method, params: promise("p1", {"ok": 1})) as (
            connection,
            _,
        ):
            assert await connection.command("x", {}) == {"ok": 1}
            assert not connection.hub.has_subscribers("p1")

    asyncio.run(body())


@pytest.mark.parametrize(
    "value",
    [None, False, 0, "", []],
    ids=["null", "false", "zero", "empty string", "empty list"],
)
def test_a_falsy_result_is_returned_unchanged(value):
    async def body():
        async with connected(lambda method, params: result(value)) as (
            connection,
            _,
        ):
            return await connection.command("x", {})

    returned = asyncio.run(body())
    assert type(returned) is type(value)
    assert returned == value


def test_subscribing_with_a_null_reply_raises_protocol_error():
    async def body():
        async with connected(lambda method, params: result(None)) as (
            connection,
            _,
        ):

            async def callback(key, value):
                pass

            with pytest.raises(ProtocolError):
                await connection.subscribe("x", {}, callback)

    asyncio.run(body())


@pytest.mark.parametrize(
    "data, expected",
    [
        ({"error": "Error: boom", "stack": "..."}, "Error: boom"),
        ("plain", "Promise rejected: 'plain'"),
    ],
)
def test_rejected_promise_raises(data, expected):
    async def body():
        async with connected(
            lambda method, params: promise("p1", data, rejected=True)
        ) as (connection, _):
            with pytest.raises(ProtocolError) as raised:
                await connection.command("x", {})
            assert str(raised.value) == expected

    asyncio.run(body())


def test_promise_that_never_arrives_times_out_and_unsubscribes():
    async def body():
        async with connected(
            lambda method, params: promise("p1", deliver=False), timeout=0.2
        ) as (connection, _):
            with pytest.raises(TimeoutError):
                await connection.command("x", {})
            await asyncio.sleep(0.1)  # Let the inner wait give up too.
            assert not connection.hub.has_subscribers("p1")

    asyncio.run(body())


def test_closing_during_a_promise_wait_fails_at_once():
    async def body():
        async with connected(
            lambda method, params: promise("p1", deliver=False), timeout=5
        ) as (connection, _):
            command = asyncio.create_task(connection.command("x", {}))
            await asyncio.sleep(0.1)
            connection.close()
            # Well within TIMEOUT.
            with pytest.raises(ConnectionClosedError):
                await asyncio.wait_for(command, timeout=1)

    asyncio.run(body())


def test_closing_while_waiting_for_a_reply_fails_at_once():
    async def body():
        async with connected(lambda method, params: [], timeout=5) as (
            connection,
            _,
        ):
            command = asyncio.create_task(connection.command("x", {}))
            await asyncio.sleep(0.1)
            connection.close()
            with pytest.raises(ConnectionClosedError):
                await asyncio.wait_for(command, timeout=1)

    asyncio.run(body())


def test_losing_the_connection_fails_a_waiting_command_at_once():
    async def body():
        async with connected(lambda method, params: [], timeout=5) as (
            connection,
            fake,
        ):
            command = asyncio.create_task(connection.command("x", {}))
            await asyncio.sleep(0.1)
            fake.close()  # The socket dies; nobody called connection.close().
            with pytest.raises(ConnectionClosedError):
                await asyncio.wait_for(command, timeout=1)

    asyncio.run(body())


def test_sending_after_close_raises_connection_closed_error():
    async def body():
        async with connected(lambda method, params: result(None)) as (
            connection,
            _,
        ):
            connection.close()
            with pytest.raises(ConnectionClosedError):
                await connection.command("x", {})

    asyncio.run(body())


def test_busy_error_fails_the_waiting_command_and_receiving_continues():
    replies = iter([busy(), result({"ok": 1})])

    async def body():
        async with connected(lambda method, params: next(replies)) as (
            connection,
            _,
        ):
            with pytest.raises(BusyError):
                await connection.command("x", {})
            # The connection still works.
            assert await connection.command("x", {}) == {"ok": 1}

    asyncio.run(body())


def test_busy_error_fails_the_oldest_waiting_command():
    # The first command's answer hasn't come yet when the busy error arrives,
    # so the busy error answers the first command, not the second.
    replies = iter([[], busy(), result({"ok": 3})])

    async def body():
        async with connected(lambda method, params: next(replies), timeout=0.5) as (
            connection,
            _,
        ):
            first = asyncio.create_task(connection.command("first", {}))
            await asyncio.sleep(0.1)
            second = asyncio.create_task(connection.command("second", {}))
            with pytest.raises(BusyError):
                await first
            with pytest.raises(TimeoutError):
                await second
            assert await connection.command("third", {}) == {"ok": 3}

    asyncio.run(body())


def test_other_error_without_id_raises_protocol_error_and_receiving_continues():
    other = {"id": None, "error": {"code": -32600, "message": "Invalid request"}}
    replies = iter([other, result({"ok": 1})])

    async def body():
        async with connected(lambda method, params: next(replies)) as (
            connection,
            _,
        ):
            with pytest.raises(ProtocolError) as raised:
                await connection.command("x", {})
            assert not isinstance(raised.value, BusyError)
            assert await connection.command("x", {}) == {"ok": 1}

    asyncio.run(body())


def test_a_reply_that_arrives_before_the_command_listens_is_delivered():
    # command() sends first and subscribes for the reply afterwards. Here the
    # reply is received while the send is still returning; the hub must keep
    # it until the command subscribes.
    async def body():
        async with connected(lambda method, params: result({"ok": 1})) as (
            connection,
            fake,
        ):
            queue_reply = fake.send_message

            def send_then_return_late(*args):
                queue_reply(*args)
                time.sleep(0.2)

            fake.send_message = send_then_return_late
            assert await connection.command("x", {}) == {"ok": 1}

    asyncio.run(body())


def test_a_cancelled_command_does_not_break_the_next_ones():
    # As when Ctrl-C cancels a command that is waiting for its reply.
    replies = iter([[], result({"ok": 2}), []])

    async def body():
        async with connected(lambda method, params: next(replies)) as (
            connection,
            fake,
        ):
            first = asyncio.create_task(connection.command("first", {}))
            await asyncio.sleep(0.1)
            (first_id,) = connection._unanswered_ids
            first.cancel()
            with pytest.raises(asyncio.CancelledError):
                await first
            assert not connection.hub.has_subscribers(first_id)

            # Its reply arrives late, and is ignored.
            fake._incoming.put({"id": first_id, "result": {"ok": 1}})
            assert await connection.command("second", {}) == {"ok": 2}

            # A busy error now answers the command waiting for it, not the
            # cancelled one.
            third = asyncio.create_task(connection.command("third", {}))
            await asyncio.sleep(0.1)
            fake._incoming.put(busy())
            with pytest.raises(BusyError):
                await third

    asyncio.run(body())


class FakeRawSocket:
    """Stands in for the websocket-client socket under _SlobsWebSocket."""

    def __init__(self, replies):
        self.replies = list(replies)
        self.sent = []
        self.connected = True

    def send(self, message):
        self.sent.append(json.loads(message))

    def recv(self):
        return json.dumps(self.replies.pop(0))

    def close(self):
        self.connected = False


def login_reply():
    return {"jsonrpc": "2.0", "id": "auth_request", "result": True}


def test_login_raises_busy_error_at_once():
    raw = FakeRawSocket([busy(), login_reply()])
    with patch("pyslobs.connection.create_connection", lambda *a, **k: raw):
        with pytest.raises(BusyError):
            _SlobsWebSocket(ConnectionConfig(token="t"))
    # No retry: the login was sent once.
    assert [m["method"] for m in raw.sent] == ["auth"]
