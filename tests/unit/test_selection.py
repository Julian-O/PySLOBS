import asyncio

import pytest

from fakes import connected, result
from pyslobs import ICrop, IVec2
from models import scene_item_json
from pyslobs.slobs.factories import scene_factory
from pyslobs.slobs.selection import Selection
from pyslobs.slobs.selectionservice import SelectionService
from pyslobs.slobs.scenenode import SceneItem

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
        # Streamlabs Desktop accepts partial dicts; they're passed on unchanged.
        ({"position": {"x": 10}}, {"position": {"x": 10}}),
        (
            {"crop": ICrop(bottom=1, left=2, right=3, top=4)},
            {"crop": {"bottom": 1, "left": 2, "right": 3, "top": 4}},
        ),
    ],
)
def test_set_transform_sends_dicts(transform, expected):
    assert sent_args(lambda s: s.set_transform(transform)) == [expected]


SELECTING_CALLS = [
    lambda s: s.add(["b"]),
    lambda s: s.select(["b"]),
    lambda s: s.deselect(["b"]),
    lambda s: s.reset(),
    lambda s: s.invert(),
    lambda s: s.select_all(),
]


def run_selecting_call(make, call, reply):
    """Call a selecting method, then get_ids() on what it returned."""

    async def body():
        async with connected(
            lambda method, params: result([] if method == "getIds" else reply)
        ) as (connection, fake):
            selection = make(connection)
            returned = await call(selection)
            await returned.get_ids()
            sent = [params["resource"] for _, params in fake.sent]
            return selection, returned, sent

    return asyncio.run(body())


@pytest.mark.parametrize("call", SELECTING_CALLS)
def test_selection_service_selecting_methods_return_the_service(call):
    # Streamlabs Desktop replies with the resource id "Selection[]", which
    # names a new empty selection with no scene (bug 11).
    reply = {
        "_type": "HELPER",
        "resourceId": "Selection[]",
        "lastSelectedId": "b",
        "selectedIds": ["a", "b"],
    }
    service, returned, resources = run_selecting_call(SelectionService, call, reply)
    assert returned is service
    assert resources == ["SelectionService", "SelectionService"]


@pytest.mark.parametrize("call", SELECTING_CALLS)
def test_selection_selecting_methods_return_a_new_selection(call):
    # Streamlabs Desktop rebuilds a Selection from its resource id on every
    # call, and the reply's resourceId still holds the original ids (bug 10).
    # The new ids are in selectedIds.
    original = 'Selection["scene1",["a"]]'
    reply = {
        "_type": "HELPER",
        "resourceId": original,
        "lastSelectedId": "b",
        "selectedIds": ["a", "b"],
    }
    selection, returned, resources = run_selecting_call(
        lambda connection: Selection(connection, original), call, reply
    )
    assert returned is not selection
    assert isinstance(returned, Selection)
    assert selection._resource_id == original
    assert resources == [original, 'Selection["scene1", ["a", "b"]]']


def test_get_last_selected_returns_the_node():
    async def body():
        async with connected(
            lambda method, params: result(scene_item_json(name="Last"))
        ) as (connection, fake):
            node = await Selection(connection, RESOURCE_ID).get_last_selected()
            [(method, _)] = fake.sent
            return node, method

    node, method = asyncio.run(body())
    assert method == "getLastSelected"
    assert isinstance(node, SceneItem)
    assert node.name == "Last"


@pytest.mark.parametrize(
    "ids, expected_args",
    [
        (["a", "b"], [["a", "b"]]),
        (None, []),
    ],
)
def test_scene_get_selection_sends_ids_as_one_argument(ids, expected_args):
    async def body():
        async with connected(
            lambda method, params: result(
                {"resourceId": 'Selection["scene1",["a","b"]]'}
            )
        ) as (connection, fake):
            scene = scene_factory(
                connection,
                {
                    "resourceId": 'Scene["scene1"]',
                    "id": "scene1",
                    "name": "Scene",
                    "nodes": [],
                },
            )
            selection = await scene.get_selection(ids)
            [(method, params)] = fake.sent
            return selection, method, params["args"]

    selection, method, args = asyncio.run(body())
    assert method == "getSelection"
    assert args == expected_args
    assert isinstance(selection, Selection)
