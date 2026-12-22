import pytest

import pyslobs  # noqa: F401  Registers the classes the factories build.
from pyslobs.slobs.factories import sceneitem_factory
from pyslobs.slobs.typedefs import IVec2

from models import scene_item_json


@pytest.mark.parametrize("position", [[3, 4], {"x": 3, "y": 4}])
def test_position_becomes_ivec2(position):
    # Streamlabs sends the position as either a list or a dict.
    item = sceneitem_factory(None, scene_item_json(position))
    assert item.transform.position == IVec2(x=3, y=4)
