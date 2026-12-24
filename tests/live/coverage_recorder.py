"""
Record which API methods and events the exercises call, and in which kind of
exercise: read-only (R), UI (U), read-write (W) or destructive (D).

Only used when an exercise is run with --record-coverage (see runexercise.py).
The results are merged into coverage.json, which make_coverage.py turns into
COVERAGE.md.

The kind of exercise comes from the call stack: the nearest function named
exercise_<something>_ro, _ui, _rw or _destructive. A request made where no
such function is on the stack (e.g. in a separate task) gets the kind of the
exercise passed to run_exercise, or "?" if that doesn't say either.
"""

import json
import re
import sys
from pathlib import Path

DEFAULT_PATH = Path(__file__).parent / "coverage.json"

_EXERCISE_NAME = re.compile(r"^exercise_\w+_(ro|ui|rw|destructive)$")
_LETTERS = {"ro": "R", "ui": "U", "rw": "W", "destructive": "D"}
UNKNOWN = "?"


def kind_of(function_name: str) -> str | None:
    """The letter for an exercise function's name, or None if it has none."""
    match = _EXERCISE_NAME.match(function_name)
    return _LETTERS[match.group(1)] if match else None


def _kind_from_stack(frame) -> str | None:
    while frame is not None:
        letter = kind_of(frame.f_code.co_name)
        if letter:
            return letter
        frame = frame.f_back
    return None


def _class_of(resource: str) -> str:
    # "ScenesService", or "Selection[...]", "SceneItem[...]" for classes.
    return resource.split("[", 1)[0]


class CoverageRecorder:
    def __init__(self, default_kind: str | None = None, path: Path = DEFAULT_PATH):
        self.default_kind = default_kind or UNKNOWN
        self.path = Path(path)
        # class name -> method or event name -> set of letters
        self.calls: dict[str, dict[str, set[str]]] = {}

    def install(self, connection) -> None:
        """Wrap connection.command, which every request and subscription uses."""
        original = connection.command

        async def command(method, params):
            self.record(params.get("resource", ""), method, sys._getframe(1))
            return await original(method, params)

        connection.command = command

    def record(self, resource: str, method: str, frame=None) -> None:
        kind = _kind_from_stack(frame) or self.default_kind
        methods = self.calls.setdefault(_class_of(resource), {})
        methods.setdefault(method, set()).add(kind)

    def save(self) -> None:
        """Merge what was recorded into the file, keeping earlier runs."""
        merged: dict[str, dict[str, set[str]]] = {}
        if self.path.exists():
            for class_name, methods in json.loads(self.path.read_text()).items():
                for method, kinds in methods.items():
                    merged.setdefault(class_name, {})[method] = set(kinds)
        for class_name, methods in self.calls.items():
            for method, kinds in methods.items():
                merged.setdefault(class_name, {}).setdefault(method, set()).update(
                    kinds
                )
        result = {
            class_name: {
                method: sorted(merged[class_name][method])
                for method in sorted(merged[class_name])
            }
            for class_name in sorted(merged)
        }
        self.path.write_text(json.dumps(result, indent=2) + "\n")
