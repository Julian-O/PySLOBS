import asyncio

import pytest

from fakes import connected, result
from pyslobs import IVec2
from pyslobs.slobs.selection import Selection

RESOURCE_ID = 'Selection["abc"]'


def sent_args(call):
    """Run call(selection) against the fake; return the args sent."""

    async def body():
        async with connected(lambda method, params: result(None)) as (
            connection,
            fake,
        ):
            await call(Selection(connection, RESOURCE_ID))
            [(_, params)] = fake.sent
            return params["args"]

    return asyncio.run(body())


@pytest.mark.parametrize(
    "call, expected",
    [
        (lambda s: s.scale(IVec2(5, 6)), [{"x": 5, "y": 6}]),
        (
            lambda s: s.scale(IVec2(1, 2), IVec2(0.5, 0.5)),
            [{"x": 1, "y": 2}, {"x": 0.5, "y": 0.5}],
        ),
        (
            lambda s: s.scale_with_offset(IVec2(10, 10), IVec2(2, 3)),
            [{"x": 10, "y": 10}, {"x": 2, "y": 3}],
        ),
    ],
)
def test_vectors_are_sent_as_x_y_dicts(call, expected):
    assert sent_args(call) == expected
