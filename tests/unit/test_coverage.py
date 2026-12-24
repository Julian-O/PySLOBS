"""The exercise-coverage recorder and table generator (tests/live)."""

import asyncio
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "live"))

import make_coverage  # noqa: E402
from coverage_recorder import CoverageRecorder, kind_of  # noqa: E402

# --- The recorder ---


class FakeConnection:
    async def command(self, method, params):
        return "reply"


async def step(conn):
    # Not an exercise function itself: the kind comes from further up.
    return await conn.command("getModel", {"resource": 'Scene["s1"]', "args": []})


async def exercise_fake_rw(conn):
    return await step(conn)


async def exercise_fake_ro(conn):
    return await conn.command("sceneSwitched", {"resource": "ScenesService"})


def test_kind_comes_from_the_nearest_exercise_function():
    async def exercise_outer_destructive(conn):
        await exercise_fake_rw(conn)
        await exercise_fake_ro(conn)

    recorder = CoverageRecorder()
    conn = FakeConnection()
    recorder.install(conn)
    assert asyncio.run(exercise_fake_rw(conn)) == "reply"
    asyncio.run(exercise_outer_destructive(conn))
    assert recorder.calls == {
        "Scene": {"getModel": {"W"}},
        "ScenesService": {"sceneSwitched": {"R"}},
    }


def test_a_call_outside_any_exercise_function_gets_the_default_kind():
    recorder = CoverageRecorder(default_kind=kind_of("exercise_all_ui"))
    conn = FakeConnection()
    recorder.install(conn)
    asyncio.run(step(conn))
    assert recorder.calls == {"Scene": {"getModel": {"U"}}}

    recorder = CoverageRecorder(default_kind=kind_of("exercise_all"))
    recorder.install(conn := FakeConnection())
    asyncio.run(step(conn))
    assert recorder.calls == {"Scene": {"getModel": {"?"}}}


def test_saving_merges_with_earlier_runs(tmp_path):
    path = tmp_path / "coverage.json"
    first = CoverageRecorder(default_kind="R", path=path)
    first.record("ScenesService", "getScenes")
    first.save()

    second = CoverageRecorder(default_kind="W", path=path)
    second.record("ScenesService", "getScenes")
    second.record('Selection["s1",[]]', "add")
    second.save()

    assert json.loads(path.read_text()) == {
        "ScenesService": {"getScenes": ["R", "W"]},
        "Selection": {"add": ["W"]},
    }


# --- The generator ---


SOURCE = """
class SlobsBase:
    pass

class SlobsService(SlobsBase):
    pass

class Shared:
    async def a(self):
        await self._connection.command("shared", self._prepared_params())

class Thing(SlobsBase, Shared):
    async def b(self):
        await self._connection.command("own", self._prepared_params())

class ThingService(SlobsService):
    def __init__(self, connection):
        self.changed = Event(connection, "changed", self.__class__.__name__)

class NotApi:
    async def c(self):
        await self._connection.command("ignored", {})
"""


def test_scan_finds_inherited_methods_and_events(tmp_path):
    source = tmp_path / "source.py"
    source.write_text(SOURCE)
    classes = make_coverage.api_classes(make_coverage.scan([source]))
    assert classes == {
        "Thing": (False, {"shared", "own"}, set()),
        "ThingService": (True, set(), {"changed"}),
    }


def test_scan_of_pyslobs_includes_shared_and_inherited_methods():
    classes = make_coverage.api_classes(make_coverage.scan(make_coverage.SOURCE_FILES))
    for name in ("Selection", "SelectionService"):
        assert {"selectAll", "getModel"} <= classes[name][1]
    assert {"setTransform", "getModel"} <= classes["SceneItem"][1]
    assert "sceneSwitched" in classes["ScenesService"][2]
    assert "SceneNode" not in classes  # Only its subclasses are used.


def test_render_shows_letters_strongest_colour_and_unmatched_calls(tmp_path):
    classes = {"Thing": (False, {"own", "shared"}, set())}
    coverage = {"Thing": {"own": ["U", "W"], "gone": ["R"]}}
    text = make_coverage.render(classes, coverage)
    assert "🟨 `own` UI RW" in text
    assert "⬛ `shared`" in text
    assert "**Methods**: 1 of 2 exercised" in text
    assert "| [Thing](#thing) | 2 | 1 | 0 | 1 | 1 | 0 |" in text
    assert "- `Thing.gone`" in text
