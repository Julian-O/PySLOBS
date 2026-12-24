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


async def manipulate_scene_selection(conn) -> None:
    """
    Read-write: acts on items through a Selection made from a temporary
    scene. The scene is never made active, so nothing changes on stream, and
    it is deleted at the end; the source made for it goes with its last
    scene item.

    Checks that actions apply to the ids the Selection holds after chaining:
    before bug 10 was fixed, they applied to the ids it was first made with.
    """
    sos = SourcesService(conn)
    path = Path(__file__).parent / "testpattern.jpg"

    async with TestScene(conn) as scene:
        source = await sos.create_source(
            "test pattern 3", "image_source", {"file": str(path)}, options=None
        )
        items = []
        try:
            first = await scene.add_source(source_id=source.source_id, options=None)
            items.append(first)
            second = await scene.add_source(source_id=source.source_id, options=None)
            items.append(second)

            sel = await scene.get_selection([first.id_])
            sel = await sel.add([second.id_])

            await sel.set_visibility(False)
            await sel.rotate(45)
            await sel.set_settings(dict(locked=True))

            for item in (first, second):
                await item.reload()
                print(
                    f"{item.id_}: visible {item.visible},"
                    f" rotation {item.transform.rotation}, locked {item.locked}"
                )
                assert not item.visible
                assert item.transform.rotation == 45
                assert item.locked

            sel = await sel.deselect([second.id_])
            await sel.set_settings(dict(locked=False))
            await first.reload()
            await second.reload()
            assert not first.locked, "first was still selected"
            assert second.locked, "second had been deselected"
            print("Actions through a scene Selection apply to its current ids.")
        finally:
            # Once the source is in the scene, removing the scene (TestScene)
            # removes it with the last item. Removing it directly while items
            # use it would break the scene (see SourcesService.remove_source).
            if not items:
                await sos.remove_source(source.source_id)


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

        # The chaining style the docstrings recommend: always use the result.
        s = sts
        s = await s.select([a])
        await check("select([a])", s, True, False)
        s = await s.add([b])
        await check("add([b])", s, True, True)
        s = await s.deselect([a])
        await check("deselect([a])", s, False, True)
        s = await s.invert()
        await check("invert()", s, True, False)
        s = await s.reset()
        ids = await s.get_ids()
        print(f"After reset(): {len(ids)} id(s) selected: {ids}")
        assert not ids
        s = await s.select_all()
        await check("select_all()", s, True, True)
        assert s is sts, "SelectionService's methods return the service"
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

    Checks get_selection with several ids, that add() returns a new
    Selection holding the new ids (bug 10: Streamlabs Desktop rebuilds a
    selection from its resource id on every call, so the change must be
    carried by the returned object), the whole select/add/deselect/invert/
    reset/select_all chain, and the read methods.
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

    # The whole chain, in the style the docstrings recommend.
    async def ids_of(step, s):
        ids = await s.get_ids()
        print(f"After {step}: {len(ids)} id(s)")
        return ids

    s = await scene.get_selection([a])
    s = await s.select([b])
    ids = await ids_of("select([b])", s)
    assert b in ids and a not in ids, ids
    s = await s.add([a])
    ids = await ids_of("add([a])", s)
    assert a in ids and b in ids, ids
    s = await s.deselect([a])
    ids = await ids_of("deselect([a])", s)
    assert a not in ids and b in ids, ids
    s = await s.invert()
    ids = await ids_of("invert()", s)
    # b may come back through its folder (selecting a folder selects its
    # contents), so only a is checked.
    assert a in ids, ids
    s = await s.reset()
    ids = await ids_of("reset()", s)
    assert not ids, ids
    s = await s.select_all()
    ids = await ids_of("select_all()", s)
    assert a in ids and b in ids, ids

    # Read methods, on the select_all() result.
    model = await s.get_model()
    assert set(model.selected_ids) == set(ids), model
    assert await s.get_size() == len(ids)
    assert await s.is_selected(a)
    item_ids = [item.id_ for item in await s.get_items()]
    assert a in item_ids and b in item_ids, item_ids
    assert (await s.get_scene()).source_id == scene.source_id
    assert await s.scene_id() == scene.source_id
    assert await s.get_last_selected_id() in ids
    assert await s.get_inverted_ids() == []
    clone = await s.clone()
    assert set(await clone.get_ids()) == set(ids)
    print("Read methods on a Selection: get_model, get_size, is_selected,")
    print("get_items, get_scene, scene_id, get_last_selected_id,")
    print("get_inverted_ids and clone all agree.")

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
    await manipulate_scene_selection(conn)


if __name__ == "__main__":
    import logging

    logging.basicConfig(level=logging.DEBUG)
    from tests.live.runexercise import run_exercise

    run_exercise(exercise_selection_ro)
