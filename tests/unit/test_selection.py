import asyncio

import pytest

from fakes import connected, result
from pyslobs import ICrop, IVec2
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


@pytest.mark.parametrize(
    "transform, expected",
    [
        ({"rotation": 12}, {"rotation": 12}),
        ({"position": IVec2(100, 50)}, {"position": {"x": 100, "y": 50}}),
        ({"scale": (2, 3)}, {"scale": {"x": 2, "y": 3}}),
        # Upstream accepts partial dicts; they're passed on unchanged.
        ({"position": {"x": 10}}, {"position": {"x": 10}}),
        (
            {"crop": ICrop(bottom=1, left=2, right=3, top=4)},
            {"crop": {"bottom": 1, "left": 2, "right": 3, "top": 4}},
        ),
    ],
)
def test_set_transform_sends_dicts(transform, expected):
    assert sent_args(lambda s: s.set_transform(transform)) == [expected]
