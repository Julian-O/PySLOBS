# Architecture

## Layers (bottom up)

1. **`config.py`**: `ConnectionConfig` (token, domain, port).
   `config_from_ini()` searches the cwd and home directory for
   `pyslobs.ini` and `.pyslobs`. `config_from_ini_else_stdin()` prompts for
   the token if no ini file is found.

2. **`connection._SlobsWebSocket`**: synchronous (not asyncio). It wraps
   `websocket-client`, authenticates using `TcpServerService.auth`, builds
   JSON-RPC 2.0 messages and receives and decodes them. It handles network
   errors by closing.

3. **`connection.SlobsConnection`**: the asyncio layer. Blocking sends and
   receives run in an executor thread.
   - `background_processing()` (= `_receive_and_dispatch`) must be awaited
     by the client. It pumps messages into the hub: replies are keyed by
     message `id`, events by `result.resourceId`.
   - An error with no `id` (e.g. Streamlabs Desktop's "API server is busy")
     answers the oldest request not yet answered: Streamlabs Desktop handles
     requests one at a time, in order. `_unanswered_ids` records ids in the
     order they go on the wire (under a lock). The matched command raises
     `BusyError` or `ProtocolError`, and receiving continues.
   - `command()` sends, then waits up to `TIMEOUT` (5 s) for a reply. If the
     reply is a `PROMISE`, it waits for the event that resolves it.
   - `subscribe()` and `unsubscribe()` register callbacks against a
     subscription's resource id. The server is told to unsubscribe only when
     no local subscribers remain.
   - Message ids come from a module-level counter.

4. **`pubsubhub.PubSubHub`**: routes messages by key to async callbacks,
   which run as tasks. It buffers up to 10 undelivered messages per key, so
   a reply that arrives before its subscriber is registered isn't lost. It
   can also notify callbacks on unsubscribe or close (the `UNSUBSCRIBED` and
   `CLOSED` sentinels).

5. **`apibase.py`**: base classes that map the Streamlabs API concepts:
   - Service → `SlobsService`. Its `resource_id` is the class name.
   - Class → `SlobsClass`, with `resource_id` and `source_id`. Property
     values are strict snapshots: only fetching or `reload()` changes them.
     `reload()` sends `getModel` and rebuilds the object with the class's
     `_model_factory`, keeping the ids (some replies lack `resourceId`).
   - Interface → `namedtuple`. Type → `Enum`.
   - `Event` wraps a subscribable service event. `subscribe()` returns an
     `_EventSubscription`, which can be used as an async context manager.

6. **`slobs/`**: one module per Service or Class. Methods call
   `self._connection.command(<jsMethodName>, self._prepared_params([...]))`
   and turn the JSON reply into Python objects.
   - `factories.py` builds `SlobsClass` instances from JSON dicts. Classes
     register themselves (`register(cls)`) so the factories avoid circular
     imports. The factories also absorb Streamlabs Desktop's
     inconsistencies (missing ids, position as a list or a dict).
   - `typedefs.py` holds the namedtuples, enums and dict-translation helpers.
   - `selectionbase.py` holds the behaviour shared by `Selection` and
     `SelectionService`.

`pyslobs/__init__.py` is the public surface.

## Shutdown
`SlobsConnection.close()` closes the socket. `background_processing` then
notices and cleans up (closes the hub, notifying `CLOSED` subscribers). The
same happens when the connection is lost. Commands subscribe with
`notify_on_close`, so a command still waiting raises `ConnectionClosedError`
at once. Calling a method after that raises `ConnectionClosedError` too.

## Tests ("exercises")
Streamlabs Desktop's behaviour depends on the app version, the hardware and the
configuration, so most testing is manual "exercising" against a live app.
See `PROGRESS.md`.
Live exercises are in `tests/live/`.
- `ex_*.py`: each file has `_ro`, `_rw`, UI and destructive
  functions. `ex_all.py` runs them all. `runexercise.py` is the harness.
- `preservers.py`: async context managers that create temporary resources
  or restore state afterwards (`TestScene`, `StudioModeDisabled`, …).
- `formatters.py`: pretty-printers for the exercise output.
- `coverage_recorder.py` and `make_coverage.py`: with `--record-coverage`,
  `runexercise.py` records each request's class, method and kind of
  exercise into `coverage.json`; `make_coverage.py` turns that into
  `COVERAGE.md`. The kind comes from the nearest function on the call stack
  named `exercise_*_ro`, `_ui`, `_rw` or `_destructive`, so exercise group
  functions must keep those suffixes.
- `test_stress.py` and `test_networkfailures.py`: unittest-style, but they
  still need a live app.

Offline unit tests are in `tests/unit/`, run with pytest. `fakes.py`
replaces `_SlobsWebSocket` with `FakeWebSocket`, which records each command
sent and answers with scripted replies (immediate results, errors, and
promises that resolve, reject or never arrive). `connected()` gives a
`SlobsConnection` with background processing running. The tests can check
what was sent as well as what came back, but they only show what PySLOBS
does with the replies we script; whether Streamlabs really sends those
replies still needs the live exercises.

`examples/` holds small user-facing demo scripts. They aren't packaged.
