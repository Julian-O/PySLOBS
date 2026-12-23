"""
Streamlabs Desktop replies null when nothing is found or created. These
methods must return None for that, not crash in a factory.
"""

import asyncio

import pytest

from fakes import connected, result
from pyslobs import ScenesService, SourcesService
from pyslobs.slobs.factories import scene_factory


def a_scene(connection):
    return scene_factory(
        connection,
        {"resourceId": 'Scene["scene1"]', "id": "scene1", "name": "Scene", "nodes": []},
    )


@pytest.mark.parametrize(
    "call",
    [
        lambda c: ScenesService(c).get_scene("missing"),
        lambda c: a_scene(c).get_node("missing"),
        lambda c: a_scene(c).get_folder("missing"),
        lambda c: a_scene(c).add_source("missing"),
        lambda c: a_scene(c).create_and_add_source("Name", "image_source"),
        lambda c: a_scene(c).add_file("C:/missing.png"),
        lambda c: SourcesService(c).get_source("missing"),
    ],
    ids=[
        "ScenesService.get_scene",
        "Scene.get_node",
        "Scene.get_folder",
        "Scene.add_source",
        "Scene.create_and_add_source",
        "Scene.add_file",
        "SourcesService.get_source",
    ],
)
def test_a_null_reply_returns_none(call):
    async def body():
        async with connected(lambda method, params: result(None)) as (connection, _):
            return await call(connection)

    assert asyncio.run(body()) is None
