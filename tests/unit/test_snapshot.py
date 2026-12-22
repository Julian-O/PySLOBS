"""
Cached attributes are snapshots: only fetching or reload() changes them.
"""

import asyncio

from fakes import connected, result
from models import scene_item_json
from pyslobs import IVec2
from pyslobs.slobs.audiosource import AudioSource
from pyslobs.slobs.factories import scene_factory, sceneitem_factory

ITEM_RESOURCE_ID = 'SceneItem["scene1","item1","source1"]'


def run(responder, action):
    """Run action(connection, fake) against the fake; return its result."""

    async def body():
        async with connected(responder) as (connection, fake):
            return await action(connection, fake)

    return asyncio.run(body())


def test_setters_do_not_change_the_snapshot():
    async def action(connection, fake):
        item = sceneitem_factory(connection, scene_item_json())
        await item.set_visibility(False)
        await item.set_scale(IVec2(2, 2))
        await item.set_settings({"locked": True})
        return item

    item = run(lambda method, params: result(None), action)
    assert item.visible is True
    assert item.locked is False
    assert item.transform.scale == IVec2(1, 1)


def test_reload_replaces_the_snapshot():
    reply = scene_item_json(position={"x": 30, "y": 40}, name="Renamed")

    async def action(connection, fake):
        item = sceneitem_factory(connection, scene_item_json())
        await item.reload()
        return item, fake.sent

    item, sent = run(lambda method, params: result(reply), action)
    assert sent == [("getModel", {"resource": ITEM_RESOURCE_ID, "args": []})]
    assert item.name == "Renamed"
    assert item.transform.position == IVec2(30, 40)


def test_scene_set_name_does_not_change_the_snapshot():
    async def action(connection, fake):
        scene = scene_factory(connection, {"id": "scene1", "name": "Old", "nodes": []})
        await scene.set_name("New")
        return scene

    assert run(lambda method, params: result(None), action).name == "Old"


def test_scene_reload_keeps_resource_id():
    # Streamlabs Desktop's Scene.getModel reply has no resourceId.
    scene_json = {"resourceId": 'Scene["scene1"]', "id": "scene1", "name": "Old"}
    reply = {"id": "scene1", "name": "New", "nodes": [scene_item_json()]}

    async def action(connection, fake):
        scene = scene_factory(connection, dict(scene_json, nodes=[]))
        await scene.reload()
        return scene

    scene = run(lambda method, params: result(reply), action)
    assert scene.name == "New"
    assert len(scene.nodes) == 1
    assert scene.resource_id == 'Scene["scene1"]'


def test_reload_with_nothing_cached_sends_nothing():
    async def action(connection, fake):
        await AudioSource(connection, 'AudioSource["a"]', "a").reload()
        return fake.sent

    assert run(lambda method, params: result(None), action) == []
