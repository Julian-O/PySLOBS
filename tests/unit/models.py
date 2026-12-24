"""Replies in the shape Streamlabs Desktop sends them."""


def scene_item_json(position=None, name="Item"):
    """A getModel-style reply for a scene item."""
    if position is None:
        position = {"x": 0, "y": 0}
    return {
        "resourceId": 'SceneItem["scene1","item1","source1"]',
        "sourceId": "source1",
        "id": "item1",
        "parentId": None,
        "sceneId": "scene1",
        "sceneNodeType": "item",
        "name": name,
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


def folder_json(name="Folder"):
    """A getModel-style reply for a folder, which has no resourceId.

    Replies that return the folder itself (get_folder, get_nodes, ...) add one.
    """
    return {
        "id": "folder1",
        "sceneId": "scene1",
        "sceneNodeType": "folder",
        "parentId": None,
        "name": name,
        "childrenIds": [],
    }
