"""
When a json dict is received in a reply, we create a Python instance
equivalent.

This code should not be used by the client, but it is shared between a
number of SlobsService and SlobsClasses so it has been grouped together.
"""

import json

from .typedefs import (
    TDisplayType,
    TSceneNodeType,
    ITransform,
    IVec2,
    ICrop,
    ISceneItemFolderModel,
    ISceneItemModel,
    ISceneModel,
)

CLASSES = {}


# DependencyInjection to avoid circular dependencies.
def register(cls):
    CLASSES[cls.__name__] = cls


def audiosource_factory(conn, json_dict):
    return CLASSES["AudioSource"](
        conn,
        source_id=json_dict["sourceId"],
        resource_id=json_dict["resourceId"],
    )


def scenenode_factory(connection, json_dict):
    if json_dict["sceneNodeType"] == "item":
        return sceneitem_factory(connection, json_dict)
    else:
        assert json_dict["sceneNodeType"] == "folder"
        return sceneitemfolder_factory(connection, json_dict)


def _display(json_dict):
    # Not in the published API docs. Streamlabs Desktop sends it only for
    # scene items, and leaves it out for collections never converted to
    # dual output.
    display = json_dict.get("display")
    return None if display is None else TDisplayType(display)


def _transform(json_transform):
    # We see an inconsistency in the API here.
    # Sometimes the position is a list [x, y] and sometimes a dict(x=_, y=_)
    if isinstance(json_transform["position"], list):
        position = IVec2(
            x=json_transform["position"][0],
            y=json_transform["position"][1],
        )
    else:
        position = IVec2(**json_transform["position"])
    return ITransform(
        crop=ICrop(**json_transform["crop"]),
        position=position,
        rotation=json_transform["rotation"],
        scale=IVec2(**json_transform["scale"]),
    )


def sceneitem_factory(connection, json_dict):
    return CLASSES["SceneItem"](
        connection=connection,
        resource_id=json_dict["resourceId"],
        source_id=json_dict["sourceId"],
        id_=json_dict["id"],
        # Spec says nodeId should be present, but found it wasn't.
        node_id=json_dict.get("nodeId", None),
        parent_id=json_dict["parentId"],
        scene_id=json_dict["sceneId"],
        scene_node_type=TSceneNodeType(json_dict["sceneNodeType"]),
        name=json_dict["name"],
        locked=json_dict["locked"],
        recording_visible=json_dict["recordingVisible"],
        scene_item_id=json_dict["sceneItemId"],
        stream_visible=json_dict["streamVisible"],
        transform=_transform(json_dict["transform"]),
        visible=json_dict["visible"],
        display=_display(json_dict),
    )


def scenenode_model_factory(json_dict):
    """Plain data for a scene node: an ISceneItemModel or ISceneItemFolderModel."""
    node_fields = dict(
        children_ids=json_dict.get("childrenIds"),
        id=json_dict["id"],
        parent_id=json_dict.get("parentId"),
        scene_id=json_dict["sceneId"],
        scene_node_type=TSceneNodeType(json_dict["sceneNodeType"]),
    )
    if node_fields["scene_node_type"] == TSceneNodeType.ITEM:
        return ISceneItemModel(
            **node_fields,
            scene_item_id=json_dict["sceneItemId"],
            source_id=json_dict["sourceId"],
            name=json_dict["name"],
            resource_id=json_dict["resourceId"],
            transform=_transform(json_dict["transform"]),
            visible=json_dict["visible"],
            locked=json_dict["locked"],
            stream_visible=json_dict["streamVisible"],
            recording_visible=json_dict["recordingVisible"],
            display=_display(json_dict),
        )
    # Folder models have no display: Streamlabs Desktop doesn't send one.
    return ISceneItemFolderModel(**node_fields, name=json_dict["name"])


def scene_model_factory(json_dict):
    """Plain data for a scene: an ISceneModel."""
    return ISceneModel(
        id=json_dict["id"],
        name=json_dict["name"],
        nodes=[scenenode_model_factory(node) for node in json_dict["nodes"]],
    )


def _folder_resource_id(scene_id, folder_id):
    return "SceneItemFolder" + json.dumps([scene_id, folder_id])


def _parse_resource_id(resource_id):
    """Split a resource id the way Streamlabs does: (class name, arguments)."""
    class_name = resource_id.split("[")[0]
    return class_name, json.loads(resource_id[len(class_name) :])


def sceneitemfolder_factory(connection, json_dict):
    # Found children_ids as part of the dict, but not the spec.
    # Might like to add in if useful to avoid a call.

    # Streamlabs Desktop sends a folder's resourceId only when a method
    # returns the folder object itself (get_folder, get_folders,
    # create_folder, get_nodes, ...): its RPC layer wraps such replies as
    # {"_type": "HELPER", "resourceId": ..., ...model} (Streamlabs source,
    # app/services/api/rpc-api.ts, lines 221-248 at 2eaae0c). The folder
    # model itself has none, so folders arriving as plain data inside
    # another reply (a scene's nodes) don't have one, and we build it.
    # Streamlabs turns a resource id back into an object by taking the
    # text before the first "[" as the class name and parsing the rest
    # as a JSON list of constructor arguments (app/services/api/
    # external-api.ts, lines 109-111). The folder constructor takes
    # (sceneId, nodeId). This format is undocumented, so when an id is
    # sent we check that ours would mean the same: if Streamlabs Desktop
    # changes the format, the folders we build ids for would break
    # silently.
    built = _folder_resource_id(json_dict["sceneId"], json_dict["id"])
    resource_id = json_dict.get("resourceId", built)
    assert _parse_resource_id(resource_id) == _parse_resource_id(built), (
        "Streamlabs sent a folder resourceId (%r) that differs from the one"
        " PySLOBS builds (%r). The format may have changed." % (resource_id, built)
    )
    return CLASSES["SceneItemFolder"](
        connection=connection,
        resource_id=resource_id,
        source_id=json_dict.get("sourceId"),
        id_=json_dict["id"],
        name=json_dict["name"],
        # Spec says nodeId should be present, but found it wasn't.
        node_id=json_dict.get("nodeId", None),
        parent_id=json_dict["parentId"],
        scene_id=json_dict["sceneId"],
        scene_node_type=TSceneNodeType(json_dict["sceneNodeType"]),
        # No display: Streamlabs Desktop doesn't send one for folders
        # (getExternalNodeModel leaves it out). A folder's children have it.
    )


def source_factory(connection, json_dict):
    return CLASSES["Source"](
        connection,
        # resource_ids are missing after a deletion.
        resource_id=json_dict.get("resourceId", None),
        source_id=json_dict.get("sourceId", None),
        async_=json_dict["async"],
        audio=json_dict["audio"],
        channel=json_dict.get("channel", None),
        configurable=json_dict.get("configurable", None),
        do_not_duplicate=json_dict["doNotDuplicate"],
        height=json_dict["height"],
        id_=json_dict["id"],
        muted=json_dict["muted"],
        name_=json_dict["name"],
        type_=json_dict["type"],
        video=json_dict["video"],
        width=json_dict["width"],
    )


def scene_factory(connection, json_dict):
    return CLASSES["Scene"](
        connection,
        # resource_ids are missing after a deletion.
        resource_id=json_dict.get("resourceId", None),
        source_id=json_dict["id"],
        # Names are sometimes missing. Fill in an empty name.
        name=json_dict.get("name", ""),
        id=json_dict["id"],
        nodes=[scenenode_factory(connection, node) for node in json_dict["nodes"]],
    )


def selection_factory(connection, json_dict):
    return CLASSES["Selection"](
        connection,
        # resource_ids are missing after a deletion.
        resource_id=json_dict.get("resourceId", None),
    )
