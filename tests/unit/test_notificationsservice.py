import asyncio

import pytest

from fakes import connected, result
from pyslobs import NotificationsService, NotificationType

NOTIFICATION = {
    "id": 1,
    "type": "INFO",
    "subType": "DEFAULT",
    "message": "Hello",
    "date": 1766448000000,
    "lifeTime": 8000,
    "showTime": False,
    "playSound": True,
    "unread": True,
}


def call(method_name, *args):
    """Call a NotificationsService method; return (args sent, result)."""

    async def body():
        async with connected(lambda method, params: result([NOTIFICATION])) as (
            connection,
            fake,
        ):
            method = getattr(NotificationsService(connection), method_name)
            notifications = await method(*args)
            [(_, params)] = fake.sent
            return params["args"], notifications

    return asyncio.run(body())


@pytest.mark.parametrize("method_name", ["get_all", "get_read", "get_unread"])
def test_without_a_type_sends_no_argument(method_name):
    args, notifications = call(method_name)
    assert args == []
    assert [n.message for n in notifications] == ["Hello"]


@pytest.mark.parametrize("method_name", ["get_all", "get_read", "get_unread"])
def test_with_a_type_sends_its_value(method_name):
    args, _ = call(method_name, NotificationType.WARNING)
    assert args == ["WARNING"]


def test_push_refuses_an_action_and_sends_nothing():
    async def body():
        async with connected(lambda method, params: result(NOTIFICATION)) as (
            connection,
            fake,
        ):
            with pytest.raises(ValueError):
                await NotificationsService(connection).push(
                    {"message": "Hello", "action": {"method": "x"}}
                )
            return fake.sent

    assert asyncio.run(body()) == []


def test_push_without_an_action_is_sent():
    async def body():
        async with connected(lambda method, params: result(NOTIFICATION)) as (
            connection,
            fake,
        ):
            await NotificationsService(connection).push({"message": "Hello"})
            return fake.sent

    assert asyncio.run(body()) == [
        ("push", {"resource": "NotificationsService", "args": [{"message": "Hello"}]})
    ]
