import asyncio
import warnings

import pytest

import pyslobs  # noqa: F401  Registers the classes the factories build.
from pyslobs import TDisplayType
from pyslobs.slobs.factories import (
    sceneitem_factory,
    sceneitemfolder_factory,
    scenenode_model_factory,
)
from pyslobs.slobs.typedefs import IVec2

from fakes import connected, result
from models import folder_json, scene_item_json


@pytest.mark.parametrize("position", [[3, 4], {"x": 3, "y": 4}])
def test_position_becomes_ivec2(position):
    # Streamlabs sends the position as either a list or a dict.
    item = sceneitem_factory(None, scene_item_json(position))
    assert item.transform.position == IVec2(x=3, y=4)


def test_folder_gets_a_usable_resource_id():
    folder = sceneitemfolder_factory(None, folder_json())
    assert folder.resource_id == 'SceneItemFolder["scene1", "folder1"]'


def test_folder_methods_send_the_built_resource_id():
    async def body():
        async with connected(lambda method, params: result(None)) as (
            connection,
            fake,
        ):
            folder = sceneitemfolder_factory(connection, folder_json())
            await folder.set_name("Renamed")
            [(_, params)] = fake.sent
            return params["resource"]

    assert asyncio.run(body()) == 'SceneItemFolder["scene1", "folder1"]'


def test_folder_uses_the_sent_resource_id():
    # Streamlabs Desktop sends one when a method returns the folder itself.
    # Spacing differs from ours, but it parses to the same thing.
    sent = 'SceneItemFolder["scene1","folder1"]'
    json_dict = dict(folder_json(), resourceId=sent)
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        folder = sceneitemfolder_factory(None, json_dict)
    assert folder.resource_id == sent


def test_folder_with_a_different_resource_id_fails():
    json_dict = dict(folder_json(), resourceId='SceneItemFolder["other", "f"]')
    with pytest.raises(AssertionError, match="differs from the one PySLOBS builds"):
        sceneitemfolder_factory(None, json_dict)


def test_scene_nodes_have_no_node_id():
    # Streamlabs Desktop never sends nodeId, so node_id was always None.
    assert not hasattr(sceneitem_factory(None, scene_item_json()), "node_id")
    assert not hasattr(sceneitemfolder_factory(None, folder_json()), "node_id")


def test_item_display_is_read():
    # Dual-output collections hold a "vertical" partner for every item.
    json_dict = dict(scene_item_json(), display="vertical")
    assert sceneitem_factory(None, json_dict).display == TDisplayType.VERTICAL
    assert scenenode_model_factory(json_dict).display == TDisplayType.VERTICAL


def test_item_display_is_none_when_not_sent():
    assert sceneitem_factory(None, scene_item_json()).display is None
    assert scenenode_model_factory(scene_item_json()).display is None
