import asyncio
from pathlib import Path
from pyslobs import (
    SelectionService,
    ScenesService,
    SourcesService,
    IVec2,
    ITransform,
    TDisplayType,
)

# import formatters as pp
from preservers import TestScene


async def display_status(conn) -> None:
    sts = SelectionService(conn)
    scs = ScenesService(conn)

    print(
        "Selection is in scene: ",
        (await scs.get_scene(await sts.scene_id())).name,
        "(via scene_id)",
    )
    print("Selection is in scene: ", (await sts.get_scene()).name, "(via get_scene)")

    model = await sts.get_model()
    print(f"Currently there are {len(model.selected_ids)} item(s) selected.")


async def direct_selection(conn) -> None:
    sts = SelectionService(conn)
    sos = SourcesService(conn)
    ss = ScenesService(conn)

    path = Path(__file__).parent / "testpattern.jpg"

    async with TestScene(conn) as scene:
        await ss.make_scene_active(scene.source_id)
        new_source = await sos.create_source(
            "test pattern", "image_source", {"file": str(path)}, options=None
        )

        first = await scene.add_source(source_id=new_source.source_id, options=None)
        await scene.add_source(source_id=new_source.source_id, options=None)
        middle = await scene.add_source(source_id=new_source.source_id, options=None)
        await scene.add_source(source_id=new_source.source_id, options=None)
        last = await scene.add_source(source_id=new_source.source_id, options=None)

        # We have 5 entries for test patterns. The last added is selected.
        selected_ids = await sts.get_ids()
        assert len(selected_ids) == 1
        assert first.id_ not in selected_ids
        assert middle.id_ not in selected_ids
        assert last.id_ in selected_ids

        # Select them all
        await sts.select_all()
        selected_ids = await sts.get_ids()
        assert len(selected_ids) == 5
        assert first.id_ in selected_ids
        assert middle.id_ in selected_ids
        assert last.id_ in selected_ids

        # Count them
        assert (await sts.get_size()) == 5

        # Deselect two.
        returned = await sts.deselect([first.id_, last.id_])
        assert returned is sts
        selected_ids = await returned.get_ids()
        assert first.id_ not in selected_ids
        assert middle.id_ in selected_ids
        assert last.id_ not in selected_ids

        # Repeat the check using is_selected.
        assert await sts.is_selected(middle.id_)
        assert not await sts.is_selected(last.id_)

        # Invert the selection.
        returned = await sts.invert()
        assert returned is sts
        selected_ids = await returned.get_ids()
        assert first.id_ in selected_ids
        assert middle.id_ not in selected_ids
        assert last.id_ in selected_ids

        # Select one more.
        returned = await sts.add([middle.id_])
        assert returned is sts
        selected_ids = await returned.get_ids()
        assert first.id_ in selected_ids
        assert middle.id_ in selected_ids
        assert last.id_ in selected_ids

        # Inspect via get_model
        model = await sts.get_model()
        assert model.last_selected_id == middle.id_
        assert set(model.selected_ids) == {first.id_, middle.id_, last.id_}
        # Select only one
        returned = await sts.select([middle.id_])
        assert returned is sts
        selected_ids = await returned.get_ids()
        assert first.id_ not in selected_ids
        assert middle.id_ in selected_ids
        assert last.id_ not in selected_ids

        scene_items = await sts.get_items()
        assert len(scene_items) == 1
        assert scene_items[0].id_ == middle.id_

        returned = await sts.reset()
        assert returned is sts
        scene_items = await returned.get_items()
        assert not scene_items


async def manipulate_selected(conn) -> None:
    sts = SelectionService(conn)
    sos = SourcesService(conn)
    ss = ScenesService(conn)

    path = Path(__file__).parent / "testpattern.jpg"

    async with TestScene(conn) as scene:
        await ss.make_scene_active(scene.source_id)
        new_source = await sos.create_source(
            "test pattern 2", "image_source", {"file": str(path)}, options=None
        )

        first = await scene.add_source(source_id=new_source.source_id, options=None)
        await sts.select_all()
        print(
            "Bounding rectangle of original test pattern", await sts.get_bounding_rect()
        )
        # Centre it.
        await sts.center_on_screen()
        # Flip it
        await sts.flip_x()
        await sts.flip_y()
        # Enlarge it
        await sts.fit_to_screen()

        # Scale it - no origin
        # These used to be sent as lists and Streamlabs did not understand them.
        # Tried treating as factor and as final size.
        await sts.scale(IVec2(5, 5))
        await sts.scale(IVec2(1, 1), IVec2(2, 2))
        await sts.scale_with_offset(IVec2(10, 10), IVec2(2, 2))
        # Enlarge it
        await sts.stretch_to_screen()
        await sts.reset_transform()
        await sts.rotate(45)
        await sts.set_transform(dict(rotation=12))
        await sts.set_visibility(False)
        await sts.set_visibility(True)
        await sts.set_stream_visible(False)
        await sts.set_stream_visible(True)
        await sts.set_recording_visible(False)
        await sts.set_settings(dict(locked=True))
        await sts.set_settings(dict(locked=False, recordingVisible=True))


async def select_in_active_scene(conn) -> None:
    """
    UI-affecting: changes what is selected in the editor, in the active scene,
    then restores the original selection. Changes nothing else, and doesn't
    switch scenes.
    """
    sts = SelectionService(conn)
    ss = ScenesService(conn)

    scene = await ss.active_scene()
    # Dual-output collections hold a vertical copy of every item; use the
    # ones the editor shows. Only top-level items: selecting a folder selects
    # everything inside it, so invert() would re-select a deselected item
    # through its folder.
    items = [
        item
        for item in await scene.get_items()
        if item.display != TDisplayType.VERTICAL and not item.parent_id
    ]
    if len(items) < 2:
        print(
            f"Scene {scene.name!r} has fewer than 2 top-level items;"
            " nothing to select."
        )
        return
    a, b = items[0].id_, items[1].id_
    print(f"Selecting in scene {scene.name!r}: {items[0].name!r} and {items[1].name!r}")

    saved_ids = await sts.get_ids()
    print(f"Saved the current selection ({len(saved_ids)} id(s)).")
    try:

        async def check(step, returned, expect_a, expect_b):
            ids = await returned.get_ids()
            print(f"After {step}: {len(ids)} id(s) selected: {ids}")
            assert (a in ids) == expect_a, (step, "a", ids)
            assert (b in ids) == expect_b, (step, "b", ids)

        await check("select([a])", await sts.select([a]), True, False)
        await check("add([b])", await sts.add([b]), True, True)
        await check("deselect([a])", await sts.deselect([a]), False, True)
        await check("invert()", await sts.invert(), True, False)
        returned = await sts.reset()
        ids = await returned.get_ids()
        print(f"After reset(): {len(ids)} id(s) selected: {ids}")
        assert not ids
    finally:
        await sts.select(saved_ids)
        restored = await sts.get_ids()
        print(f"Restored the selection ({len(restored)} id(s)).")
        assert set(restored) == set(saved_ids), (saved_ids, restored)


async def scene_selection_steps(conn) -> None:
    """
    Read-only: a selection made with Scene.get_selection is Streamlabs
    Desktop's private object, not the editor's selection, so changing it
    changes nothing in the app. Checked below: the editor's selection is the
    same before and after.

    Checks get_selection with several ids, and that add() returns a new
    Selection holding the new ids (bug 10: Streamlabs Desktop rebuilds a
    selection from its resource id on every call, so the change must be
    carried by the returned object).
    """
    sts = SelectionService(conn)
    ss = ScenesService(conn)

    scene = await ss.active_scene()
    # Items the editor shows; dual-output collections also hold vertical copies.
    items = [
        item
        for item in await scene.get_items()
        if item.display != TDisplayType.VERTICAL
    ]
    if len(items) < 2:
        print(f"Scene {scene.name!r} has fewer than 2 items; nothing to select.")
        return
    a, b = items[0].id_, items[1].id_
    print(f"Scene {scene.name!r}: using {items[0].name!r} and {items[1].name!r}")

    editor_ids_before = await sts.get_ids()

    # Several ids at once.
    both = await scene.get_selection([a, b])
    both_ids = await both.get_ids()
    print(f"get_selection([a, b]): {len(both_ids)} id(s): {both_ids}")
    assert a in both_ids and b in both_ids, both_ids

    # One id, then add another.
    sel = await scene.get_selection([a])
    # Selection has no public resource_id; show the internal one.
    print(f"get_selection([a]) resource id: {sel._resource_id}")
    first_ids = await sel.get_ids()
    print(f"Before add([b]): {first_ids}")
    assert a in first_ids and b not in first_ids, first_ids

    returned = await sel.add([b])
    after_ids = await returned.get_ids()
    print(f"After add([b]), asked again: {after_ids}")
    assert a in after_ids and b in after_ids, after_ids
    assert await sel.get_ids() == first_ids, "The original selection changed"

    editor_ids_after = await sts.get_ids()
    assert set(editor_ids_after) == set(editor_ids_before), (
        "The editor's selection changed",
        editor_ids_before,
        editor_ids_after,
    )
    print("The editor's selection is unchanged.")


async def exercise_selection_ro(conn):
    await display_status(conn)
    await scene_selection_steps(conn)


async def exercise_selection_ui(conn):
    await select_in_active_scene(conn)


async def exercise_selection_rw(conn):
    await direct_selection(conn)
    await manipulate_selected(conn)


if __name__ == "__main__":
    import logging

    logging.basicConfig(level=logging.DEBUG)
    from tests.live.runexercise import run_exercise

    run_exercise(exercise_selection_ro)
