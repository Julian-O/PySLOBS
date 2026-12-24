import asyncio

from fakes import connected, result
from models import folder_json, scene_item_json
from pyslobs import (
    ISceneItemFolderModel,
    ISceneItemModel,
    ISceneModel,
    IVec2,
)
from pyslobs.slobs.factories import (
    scene_factory,
    sceneitem_factory,
    sceneitemfolder_factory,
)
from pyslobs.slobs.scenenode import SceneItem


def test_get_item_takes_a_scene_item_id():
    # The parameter was misnamed scene_folder_id (copied from get_folder).
    async def body():
        async with connected(lambda method, params: result(scene_item_json())) as (
            connection,
            fake,
        ):
            scene = scene_factory(
                connection,
                {
                    "resourceId": 'Scene["scene1"]',
                    "id": "scene1",
                    "name": "Scene",
                    "nodes": [],
                },
            )
            item = await scene.get_item(scene_item_id="item1")
            [(method, params)] = fake.sent
            return item, method, params

    item, method, params = asyncio.run(body())
    assert method == "getItem"
    assert params["args"] == ["item1"]
    assert isinstance(item, SceneItem)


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


def get_model_reply(call, reply):
    """Run call(connection) against a fake that answers with reply."""

    async def body():
        async with connected(lambda method, params: result(reply)) as (
            connection,
            fake,
        ):
            model = await call(connection)
            [(method, _)] = fake.sent
            assert method == "getModel"
            return model

    return asyncio.run(body())


def a_scene(connection):
    return scene_factory(
        connection,
        {"resourceId": 'Scene["scene1"]', "id": "scene1", "name": "Scene", "nodes": []},
    )


def test_scene_get_model_returns_plain_data():
    # Streamlabs Desktop's Scene.getModel reply has no resourceId.
    reply = {
        "id": "scene1",
        "name": "Scene",
        "nodes": [scene_item_json(name="Item"), folder_json(name="Folder")],
    }
    model = get_model_reply(lambda c: a_scene(c).get_model(), reply)
    assert isinstance(model, ISceneModel)
    assert (model.id, model.name) == ("scene1", "Scene")
    item, folder = model.nodes
    assert isinstance(item, ISceneItemModel)
    assert item.name == "Item"
    assert item.transform.position == IVec2(0, 0)
    assert isinstance(folder, ISceneItemFolderModel)
    assert folder.name == "Folder"
    assert folder.children_ids == []


def test_item_get_model_returns_item_model():
    item_json = scene_item_json(name="Item")
    model = get_model_reply(
        lambda c: sceneitem_factory(c, item_json).get_model(), item_json
    )
    assert isinstance(model, ISceneItemModel)
    assert model.scene_item_id == "item1"
    assert model.children_ids is None


def test_folder_get_model_returns_folder_model():
    model = get_model_reply(
        lambda c: sceneitemfolder_factory(c, folder_json()).get_model(),
        folder_json(name="Folder"),
    )
    assert isinstance(model, ISceneItemFolderModel)
    assert model.name == "Folder"


def test_get_node_index_of_the_first_node_returns_zero():
    async def body():
        async with connected(lambda method, params: result(0)) as (connection, _):
            item = sceneitem_factory(connection, scene_item_json())
            return await item.get_node_index()

    index = asyncio.run(body())
    assert type(index) is int
    assert index == 0
