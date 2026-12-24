from __future__ import annotations

from ..apibase import SlobsService
from .selectionbase import SelectionBase
from .selection import Selection  # For the side-effects


class SelectionService(SlobsService, SelectionBase):
    """
    The editor's selection: the nodes selected in Streamlabs Desktop's editor,
    in the active scene.

    Unlike a Selection, this is one live object in Streamlabs Desktop, so
    changes last. add, select, deselect, reset, invert and select_all change
    it and return the service itself. Chaining works as for a Selection, and
    is the recommended style, because the same code then works with both:

        sel = await sel.add([item_id])
        sel = await sel.deselect([other_id])

    Side effects: the selection is the editor's own, so changes show in the
    app and replace whatever the user had selected. The user, or another
    client, can change it between your calls. It follows the active scene.
    Methods that act on the selected nodes (set_visibility, remove,
    copy_to, ...) change the scene as usual. Selecting a folder selects
    everything inside it, so invert() can re-select an item just deselected.
    """

    def __init__(self, connection):
        SlobsService.__init__(self, connection)
        SelectionBase.__init__(self)

    def _after_change(self, response) -> SelectionService:
        # Streamlabs Desktop returns the service, but with the resource id
        # "Selection[]", which names a new empty selection with no scene
        # (bug 11). The service itself is what the caller needs.
        return self
