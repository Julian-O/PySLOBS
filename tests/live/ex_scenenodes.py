import asyncio
import math
from pathlib import Path
from pyslobs import ScenesService, SourcesService, ISourceAddOptions, IVec2
import formatters as pp
from preservers import TestScene


def anchor_point(transform, width, height, origin):
    """
    Where a point of an item lies on the canvas. origin is relative to the
    item: (0, 0) is its top-left corner, (0.5, 0.5) its centre. Assumes no
    rotation and no crop.
    """
    return (
        transform.position.x + width * transform.scale.x * origin.x,
        transform.position.y + height * transform.scale.y * origin.y,
    )


def assert_same_point(before, after):
    assert all(math.isclose(b, a, abs_tol=0.5) for b, a in zip(before, after)), (
        before,
        after,
    )


async def dump_active_scene_nodes(conn):
    scenes_service = ScenesService(conn)
    active_scene = await scenes_service.active_scene()
    nodes = await active_scene.get_nodes()
    for node in nodes:
        print(await pp.str_node_tree_multiline(node, indent="", extended=True))
    if nodes:
        print("First node, as a model (plain data)")
        print(pp.str_scenenodemodel(await nodes[0].get_model()))


async def modify_scene_nodes(conn):
    ss = SourcesService(conn)
    source = await ss.create_source(
        name="Exercise Browser Source",
        type_="browser_source",
        settings={"url": "http://twitter.com/PuzzlingOldMan"},
        options=ISourceAddOptions(channel=None, is_temporary=False),
    )
    print("Added source", source)
    path = Path(__file__).parent / "testpattern.jpg"

    source = await ss.create_source(
        "test pattern", "image_source", {"file": str(path)}, options=None
    )

    async with TestScene(conn) as ts:
        print("Scene added.")
        await ts.make_active()
        print("Scene made active (via scene).")
        folder = await ts.create_folder("test_folder")
        print("Added folder")
        scene_node = await ts.add_source(source.source_id)
        print("Created scene_node from source. Here is the default transform:")
        print(scene_node.transform)

        # Make sure that the position is an integer (see Issue #7 in GitHub)
        assert scene_node.transform.position.x == 0

        # Add node to folder.
        await folder.add(scene_node.scene_item_id)

        subfolder = await ts.create_folder("sub_folder")

        # # I cannot figure how to use set_parent()
        # # Could add subfolder to folder, but defeats the point.
        # for potential_parameter in (
        #     folder.id_,
        #     folder.resource_id,
        #     folder.node_id,
        #     await folder.get_node_index(),
        #     folder.scene_id,
        #     folder.source_id,
        # ):
        #     print("Before: Subfolder's parent: ", await subfolder.get_parent())
        #     await subfolder.set_parent(potential_parameter)
        #     print("Tried to use", potential_parameter)
        #     print("After: Subfolder's parent: ", await subfolder.get_parent())

        # Properties are a snapshot of what Streamlabs Desktop sent; reload()
        # fetches the current values, so the checks test what it did.
        print("Name before:", folder.name)
        await folder.set_name("Test folder renamed")
        await folder.reload()
        print("Name after reload:", folder.name)
        assert folder.name == "Test folder renamed"

        # This exercises get_folders and get_items
        print(
            await pp.str_scene_multiline(
                ts, indent="", as_tree=True, folders_first=True
            )
        )

        # Exercise scaling. set_scale scales around an anchor point (by
        # default the item's centre) and moves the item so that point stays
        # still, so the position changes. This is by design (Streamlabs
        # source, ScalableRectangle.ts), not a Streamlabs bug.
        pattern = await scene_node.get_source()
        width, height = pattern.width, pattern.height
        print("Test pattern size:", width, "x", height)
        assert width and height, "Source size not known yet."
        centre = IVec2(0.5, 0.5)
        top_left = IVec2(0, 0)

        print("Before scaling", scene_node.transform)
        centre_before = anchor_point(scene_node.transform, width, height, centre)
        await scene_node.set_scale(IVec2(0.5, 0.8))
        await scene_node.reload()
        print("After scaling - after reload", scene_node.name, scene_node.transform)
        centre_after = anchor_point(scene_node.transform, width, height, centre)
        print("Centre before and after:", centre_before, centre_after)
        assert_same_point(centre_before, centre_after)
        assert scene_node.transform.scale == IVec2(0.5, 0.8)
        items = await folder.get_items()
        assert len(items) == 1
        refetched_scene_node = items[0]
        print(
            "After scaling - refetched value",
            refetched_scene_node.name,
            refetched_scene_node.transform,
        )

        # Scale back to full size around the top-left corner instead: the
        # corner stays still, so the position doesn't change.
        corner_before = anchor_point(scene_node.transform, width, height, top_left)
        await scene_node.set_scale(IVec2(1, 1), origin=top_left)
        await scene_node.reload()
        print("After scaling around the top-left corner", scene_node.transform)
        corner_after = anchor_point(scene_node.transform, width, height, top_left)
        print("Top-left corner before and after:", corner_before, corner_after)
        assert_same_point(corner_before, corner_after)
        assert scene_node.transform.scale == IVec2(1, 1)

        print("Wait a moment for the pattern to appear.")
        await asyncio.sleep(5)
        print(
            "Before setting",
            scene_node.locked,
            scene_node.visible,
            scene_node.stream_visible,
        )

        print("Pattern should now disappear from the screen.")
        await scene_node.set_settings(
            dict(locked=True, visible=False, stream_visible=False)
        )
        await scene_node.reload()
        print(
            "After setting - after reload",
            scene_node.locked,
            scene_node.visible,
            scene_node.stream_visible,
        )
        await asyncio.sleep(15)

        print("Pattern should now reappear on screen (not in stream though).")
        assert scene_node.locked
        assert not scene_node.visible
        await scene_node.set_visibility(visible=True)
        await scene_node.reload()
        assert scene_node.visible
        assert not scene_node.stream_visible

        await asyncio.sleep(5)

        items = await folder.get_items()
        assert len(items) == 1
        refetched_scene_node = items[0]
        print(
            "After setting - refetched value",
            refetched_scene_node.locked,
            refetched_scene_node.visible,
            refetched_scene_node.stream_visible,
        )
        assert refetched_scene_node.locked
        assert refetched_scene_node.visible
        assert not refetched_scene_node.stream_visible

        assert refetched_scene_node.resource_id == scene_node.resource_id
        assert refetched_scene_node.source_id == scene_node.source_id
        assert refetched_scene_node.id_ == scene_node.id_
        assert refetched_scene_node.node_id == scene_node.node_id

        # scene_node was created without a parent, then added to the folder;
        # its reloads picked that up.
        assert scene_node.parent_id == folder.id_
        assert refetched_scene_node.parent_id == folder.id_

        assert refetched_scene_node.scene_id == scene_node.scene_id
        assert refetched_scene_node.scene_node_type == scene_node.scene_node_type
        assert refetched_scene_node.name == scene_node.name

        await asyncio.sleep(2)
    print("Scene deleted, old scene made active (via sceneservice)")

    # Source is implicitly deleted (!)


async def exercise_scenenodes_ro(conn):
    await dump_active_scene_nodes(conn)


async def exercise_scenenodes_rw(conn):
    await modify_scene_nodes(conn)


if __name__ == "__main__":
    from tests.live.runexercise import run_exercise

    run_exercise(exercise_scenenodes_ro)
    run_exercise(exercise_scenenodes_rw)
