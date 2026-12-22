import pytest

import pyslobs  # noqa: F401  Registers the classes the factories build.
from pyslobs.slobs.factories import sceneitem_factory
from pyslobs.slobs.typedefs import IVec2


def scene_item_json(position):
    return {
        "resourceId": 'SceneItem["scene1","item1","source1"]',
        "sourceId": "source1",
        "id": "item1",
        "parentId": None,
        "sceneId": "scene1",
        "sceneNodeType": "item",
        "name": "Item",
        "locked": False,
        "recordingVisible": True,
        "sceneItemId": "item1",
        "streamVisible": True,
        "transform": {
            "crop": {"top": 0, "bottom": 0, "left": 0, "right": 0},
            "position": position,
            "rotation": 0,
            "scale": {"x": 1, "y": 1},
        },
        "visible": True,
    }


@pytest.mark.parametrize("position", [[3, 4], {"x": 3, "y": 4}])
def test_position_becomes_ivec2(position):
    # Streamlabs sends the position as either a list or a dict.
    item = sceneitem_factory(None, scene_item_json(position))
    assert item.transform.position == IVec2(x=3, y=4)
