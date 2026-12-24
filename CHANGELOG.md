# Changelog

User-visible changes, for release notes. Each entry is added in the same
commit as the change. At release time, "Unreleased" gets the version number.

## 3.0.0

### Changes you need to know about

- **Changed (existing clients may need to change):** Python 3.11 or later
  is required. Python 3.10 reached end of life in October 2026. On 3.11
  and later, `asyncio.TimeoutError` and the built-in `TimeoutError` are the
  same class, so either can be caught.
- **Changed (existing clients may need to change):** `SceneNode.node_id`
  (and so `SceneItem.node_id` and `SceneItemFolder.node_id`) is removed.
  It was always `None`, because Streamlabs Desktop never sends it. Use
  `id_`.
- **Changed (existing clients may need to change):** the properties of
  scenes, scene items, folders and sources are now strictly a snapshot of
  what Streamlabs Desktop sent when the object was fetched or reloaded.
  `set_name`, `set_visibility`, `set_settings` and `set_scale` no longer
  update them, and `Scene.get_nodes()` no longer updates `Scene.nodes`.
  Code that read a property after changing it must call `reload()` first.
  Before, some methods updated the cache and others didn't, and
  `set_scale` stored a wrong position.
- Added: `reload()` on scenes, scene items, folders and sources, which
  refreshes their properties in place.
- Fixed: a command waiting for its reply when the connection was closed
  or lost waited the full `TIMEOUT` and raised a misleading `TimeoutError`.
  It now raises `ConnectionClosedError` at once.

### Changes you likely won't notice

- **Changed (existing clients may need to change):**
  `NotificationsService.push` raises `ValueError` if given an `action`.
  Streamlabs Desktop drops a notification's action when it is pushed
  through the API, so it was silently ignored before.
- **Fixed:** `PerformanceService.get_model()` no longer raises `KeyError`
  when Streamlabs Desktop leaves a value out (e.g. bandwidth while nothing
  is streaming). A missing or null value is now `None`.
- **Changed (existing clients may need to change):** `Scene.get_item`'s
  parameter is renamed from `scene_folder_id` to `scene_item_id`, since it
  takes a scene item's id. Only calls that pass it by name are affected.
- **Changed (existing clients may need to change):** `Scene.get_model()`
  now returns an `ISceneModel` (plain data: `id`, `name`, `nodes`), and
  `SceneNode.get_model()` returns an `ISceneItemModel` or
  `ISceneItemFolderModel`, matching the Streamlabs API. Before, they
  returned live objects; the scene's had no resource id, so calling its
  methods always failed. To refresh an object, use `reload()`.
- **Changed (existing clients may need to change):** replies of `null`,
  `false`, `0`, `""` and `[]` now reach the caller as Streamlabs Desktop
  sent them (`None`, `False`, `0`, `""`, `[]`). Before, all of them came
  back as `{}`, so, for example, `has_parent()` and `can_add_source()`
  returned `{}` instead of `False`, and `get_node_index()` on the first
  node returned `{}` instead of `0`. Code that only tested `if x:` is
  unaffected; code that compared with `{}` must change.
- Added: `SceneItem.display` and `ISceneItemModel.display`, with the new
  `TDisplayType` enum. In a collection that has ever had dual output
  switched on, Streamlabs Desktop keeps a vertical copy of every item, and
  the API returns both; `display` tells them apart (`None` in collections
  never converted). See the README's "Special cases".
- Added: the model and option types that public methods return or take
  are now exported from `pyslobs`, so they no longer have to be imported
  from `pyslobs.slobs.typedefs`: `IAudioSourceModel`, `IFader`,
  `INotificationModel`, `INotificationSettings`, `IObsListOption`,
  `IPerformanceState`, `IRectangle`, `ISceneCollectionSchema`,
  `ISceneCollectionsManifestEntry`, `ISceneItemFolderModel`,
  `ISceneItemModel`, `ISceneModel`, `ISceneNodeAddOptions`,
  `ISceneNodeModel`, `ISelectionModel`, `ISourceModel`, `IStreamingState`
  and `ITransitionsServiceState`.
- **Changed (existing clients may need to change):** `select_all` (on
  `Selection` and `SelectionService`) returns a selection, like `add` and
  `select`, instead of an `ISelectionModel`. Read the ids with
  `get_ids()` or `get_model()`.
- Fixed: changes made with `Selection.add`, `select`, `deselect`, `reset`
  and `invert` were lost by the next call. They now return a new
  `Selection` holding the new ids; use the returned value
  (`sel = await sel.add(ids)`).
- Fixed: `SelectionService.add`, `select`, `deselect`, `reset` and
  `invert` returned a selection that no longer referred to the app's
  selection (an empty one with no scene). They now return the
  `SelectionService` itself.
- Fixed: PySLOBS used `asyncio.iscoroutinefunction`, which is deprecated
  in Python 3.14 (a `DeprecationWarning` on every subscription and event)
  and due to be removed in 3.16.
- Fixed: an error from Streamlabs Desktop that names no request, such as
  "API server is busy. Try again later" (sent while it loads or switches a
  scene collection), stopped PySLOBS's background processing, after which
  every command and subscription went silent. Now the command it answers
  raises an error and the connection keeps working. Connecting while
  Streamlabs Desktop is busy now raises `BusyError` instead of failing with
  "Response id mismatch".
- Fixed: `ScenesService.get_scene`, `SourcesService.get_source`,
  `Scene.get_node`, `Scene.get_folder`, `Scene.add_source`,
  `Scene.create_and_add_source` and `Scene.add_file` crashed with
  `KeyError` when nothing was found or created. They now return `None`.
- Added: `ConnectionClosedError` (a subclass of `ProtocolError`), raised
  when the connection is closed or lost: by commands waiting at the time,
  and by any command, `subscribe` or `unsubscribe` after it. These used to
  raise plain `ProtocolError`.
- Added: `BusyError` (a subclass of `ProtocolError`), raised when Streamlabs
  Desktop refuses a request because it is busy. The request was not carried
  out and can be tried again.
- Changed: the type is now optional in `NotificationsService.get_all`,
  `get_read` and `get_unread`. Without one, they return notifications of
  every type, as the Streamlabs API documents.
- Fixed: if Streamlabs Desktop sent a scene item's position as a list
  rather than a dict, `transform.position` was a 1-tuple containing an
  `IVec2` instead of an `IVec2`, so `.position.x` raised `AttributeError`.
- Fixed: two `ProtocolError` messages ("Expected void response" and
  "should include `id` or `result`") showed as a tuple with an unfilled
  `%s`/`%r` instead of a formatted message.
- Fixed: if a command's reply was a promise and the result never arrived,
  a background task waited forever and kept its subscription. It now gives
  up after `SlobsConnection.TIMEOUT` and always unsubscribes.
- Fixed: commands that fail asynchronously in Streamlabs Desktop (a
  rejected promise) now raise `ProtocolError` instead of returning the
  error details as if they were the result.
- Fixed: `PerformanceService.get_model` filled `bandwidth` and
  `frame_rate` with the number of dropped frames.
- Fixed: `Selection.scale` and `scale_with_offset` (and the same methods
  on `SelectionService`) sent their `IVec2` arguments as lists, which
  Streamlabs Desktop did not understand. They are now sent as `{x, y}`.
- Fixed: `Selection.set_transform` (and `SelectionService.set_transform`)
  sent a `position` or `scale` given as an `IVec2` or tuple, and a `crop`
  given as an `ICrop`, as lists, which Streamlabs Desktop did not
  understand. They are now sent as dicts. Dicts are still passed on
  unchanged, so partial values such as `{"x": 10}` work.
- Fixed: `Scene.add_file` always raised `TypeError` after adding the
  file. It now returns the new scene node.
- Fixed: `Selection.get_last_selected` (and
  `SelectionService.get_last_selected`) always raised `AttributeError`.
- Fixed: `Scene.get_selection(ids)` sent the ids as separate arguments,
  so Streamlabs Desktop received only the first id, as a string. The list
  is now sent as one argument.
- Fixed: every method called on a scene item folder failed, because
  Streamlabs Desktop doesn't always send folders' resource ids and PySLOBS
  used the folder's id instead. PySLOBS now uses the resource id sent, and
  builds it when none is sent.
- Changed: a malformed ini file (no `[connection]` section, no `token`, or
  a non-integer `port`) now raises `ValueError` naming the file, instead
  of `AssertionError`. Previously the checks were skipped under
  `python -O`.
- Changed: only the first ini file found is used (current directory before
  home directory). Previously every file found was read and merged, so the
  home directory's file overrode the current directory's, key by key.
- Docs: corrected the README's subscription section (missing `await`,
  parameter name, sentinel values, event and service names).
- Packaging: moved from `setup.py` to `pyproject.toml`. The MIT license is
  now declared in the package metadata, so it shows on PyPI.
