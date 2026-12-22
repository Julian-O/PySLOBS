import asyncio

from fakes import connected, result
from models import scene_item_json
from pyslobs.slobs.factories import scene_factory
from pyslobs.slobs.scenenode import SceneItem


def test_add_file_returns_the_new_node():
    async def body():
        async with connected(
            lambda method, params: result(scene_item_json(name="clip.mp4"))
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
            node = await scene.add_file("C:/clip.mp4")
            [(method, params)] = fake.sent
            return node, method, params

    node, method, params = asyncio.run(body())
    assert method == "addFile"
    assert params["args"] == ["C:/clip.mp4", None]
    assert isinstance(node, SceneItem)
    assert node.name == "clip.mp4"
