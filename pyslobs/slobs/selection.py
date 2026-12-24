from __future__ import annotations

import json

from ..apibase import SlobsBase
from .selectionbase import SelectionBase
from .factories import _parse_resource_id, register


class Selection(SlobsBase, SelectionBase):
    """
    A set of scene nodes in one scene, made with Scene.get_selection(ids).

    A Selection is a snapshot of a fixed set of ids. Streamlabs Desktop keeps
    no selection object between calls: each call rebuilds one from this
    object's resource id, Selection["<sceneId>",[<ids>]], and discards it
    afterwards.

    So add, select, deselect, reset, invert and select_all can't change this
    object. They return a NEW Selection holding the ids Streamlabs Desktop
    reports; this one keeps its original ids. Always use the result:

        sel = await sel.add([item_id])
        sel = await sel.deselect([other_id])

    Written this way, the same code also works with SelectionService, whose
    versions return the service itself.

    Side effects: none outside the selection. It is private to this client;
    making or changing it doesn't touch the editor's selection, which is
    SelectionService. Methods that act on the selected nodes (set_visibility,
    remove, copy_to, ...) change the scene as usual. Streamlabs Desktop's
    rules apply to the ids: selecting a folder selects everything inside it,
    and ids no longer in the scene are dropped.
    """

    def __init__(self, connection, resource_id):
        SlobsBase.__init__(self, connection, resource_id=resource_id)
        SelectionBase.__init__(self)

    def _after_change(self, response) -> Selection:
        # The reply's resourceId still holds the original ids (Streamlabs
        # sets it when the selection is first made), so build a new one from
        # the selectedIds it reports. Differs from the API docs, which say
        # these methods return "this selection".
        _, (scene_id, *_) = _parse_resource_id(self._resource_id)
        return Selection(
            self._connection,
            "Selection" + json.dumps([scene_id, response["selectedIds"]]),
        )


register(Selection)
