import asyncio

import pytest

from fakes import connected, error, promise, result
from pyslobs.connection import ProtocolError


def test_immediate_result_is_returned():
    async def body():
        async with connected(lambda method, params: result({"ok": 1})) as (
            connection,
            fake,
        ):
            assert await connection.command("getModel", {"resource": "X"}) == {"ok": 1}
            assert fake.sent == [("getModel", {"resource": "X"})]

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


def test_closing_during_a_promise_wait_does_not_hang():
    async def body():
        async with connected(
            lambda method, params: promise("p1", deliver=False), timeout=0.5
        ) as (connection, _):
            command = asyncio.create_task(connection.command("x", {}))
            await asyncio.sleep(0.1)
            connection.close()
            # It waits for the full TIMEOUT rather than failing at once.
            with pytest.raises(TimeoutError):
                await asyncio.wait_for(command, timeout=1)

    asyncio.run(body())
