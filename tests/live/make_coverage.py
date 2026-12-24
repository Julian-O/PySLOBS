"""
Write COVERAGE.md: which API methods and events the exercises have called.

Run it from anywhere; it needs no Streamlabs Desktop. It reads:
- pyslobs/apibase.py and pyslobs/slobs/*.py, for the methods each class
  implements (the names passed to command(...)) and the events each service
  declares (Event(connection, "name", ...)), following inheritance;
- tests/live/coverage.json, written by exercises run with --record-coverage
  (see coverage_recorder.py). Without it, everything shows as not exercised.
"""

import ast
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SOURCE_FILES = [
    ROOT / "pyslobs" / "apibase.py",
    *sorted((ROOT / "pyslobs" / "slobs").glob("*.py")),
]
COVERAGE_JSON = Path(__file__).parent / "coverage.json"
OUTPUT = ROOT / "COVERAGE.md"

# Strongest first: a method exercised in several ways shows this colour.
SQUARES = {"D": "🟧", "W": "🟨", "U": "🟪", "R": "🟦", "?": "❔"}
# Black, not white: an empty white box reads as a tick box ticked.
NOT_EXERCISED = "⬛"
# How each kind (the letter coverage.json records) is shown.
KIND_LABELS = {"R": "RO", "U": "UI", "W": "RW", "D": "D", "?": "?"}
KIND_NAMES = {
    "R": "read-only",
    "U": "user interface",
    "W": "read-write",
    "D": "destructive",
    "?": "kind unknown",
}
GRID_COLUMNS = 4


class ClassInfo:
    def __init__(self, name, bases):
        self.name = name
        self.bases = bases
        self.methods = set()
        self.events = set()


def scan(source_files) -> dict[str, ClassInfo]:
    """Every class in the files, with its own methods and events."""
    classes = {}
    for path in source_files:
        tree = ast.parse(Path(path).read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if not isinstance(node, ast.ClassDef):
                continue
            info = ClassInfo(
                node.name,
                [base.id for base in node.bases if isinstance(base, ast.Name)],
            )
            for call in ast.walk(node):
                if not isinstance(call, ast.Call):
                    continue
                name = _first_string(call, position=0)
                if isinstance(call.func, ast.Attribute) and call.func.attr == "command":
                    if name:
                        info.methods.add(name)
                elif isinstance(call.func, ast.Name) and call.func.id == "Event":
                    event = _first_string(call, position=1)
                    if event:
                        info.events.add(event)
            classes[node.name] = info
    return classes


def _first_string(call, position):
    if len(call.args) > position:
        arg = call.args[position]
        if isinstance(arg, ast.Constant) and isinstance(arg.value, str):
            return arg.value
    return None


def _ancestors(classes, name):
    """The class and every class it inherits from, among those scanned."""
    seen = []
    pending = [name]
    while pending:
        current = pending.pop()
        if current in classes and current not in seen:
            seen.append(current)
            pending.extend(classes[current].bases)
    return seen


def api_classes(classes) -> dict[str, tuple[bool, set[str], set[str]]]:
    """
    The classes users get: those derived from SlobsBase that nothing else
    derives from. Maps name -> (is_service, methods, events), inherited
    ones included.
    """
    used_as_base = {base for info in classes.values() for base in info.bases}
    result = {}
    for name in classes:
        lineage = _ancestors(classes, name)
        if "SlobsBase" not in lineage or name in used_as_base:
            continue
        methods = set().union(*(classes[c].methods for c in lineage))
        events = set().union(*(classes[c].events for c in lineage))
        result[name] = ("SlobsService" in lineage, methods, events)
    return result


def _square(kinds):
    for letter, square in SQUARES.items():
        if letter in kinds:
            return square
    return NOT_EXERCISED


def _cell(name, kinds):
    labels = " ".join(KIND_LABELS[letter] for letter in "RUWD?" if letter in kinds)
    return f"{_square(kinds)} `{name}` {labels}".rstrip()


def _grid(names, recorded):
    rows = ["|" + " |" * GRID_COLUMNS, "|" + "---|" * GRID_COLUMNS]
    cells = [_cell(name, recorded.get(name, [])) for name in sorted(names)]
    for start in range(0, len(cells), GRID_COLUMNS):
        row = cells[start : start + GRID_COLUMNS]
        row += [""] * (GRID_COLUMNS - len(row))
        rows.append("| " + " | ".join(row) + " |")
    return rows


def _counts(names, recorded):
    exercised = [recorded[name] for name in names if recorded.get(name)]
    return [len(names), len(exercised)] + [
        sum(letter in kinds for kinds in exercised) for letter in "RUWD"
    ]


def render(classes, coverage) -> str:
    """The Markdown for COVERAGE.md."""
    order = sorted(classes, key=lambda name: (not classes[name][0], name))
    legend = " · ".join(
        [f"{NOT_EXERCISED} not exercised"]
        + [
            f"{SQUARES[letter]} {KIND_LABELS[letter]} {KIND_NAMES[letter]}"
            for letter in "RUWD?"
        ]
    )
    lines = [
        "# Exercise coverage",
        "",
        "Generated by `tests/live/make_coverage.py`. Don't edit it by hand: see",
        "`PROGRESS.md` for how to update it.",
        "",
        "Which of the API's methods and events the exercises call, and in which",
        "kind of exercise. A name exercised in several kinds lists every kind;",
        "its colour is the strongest of them.",
        "",
        legend,
        "",
        "| | Implemented | Exercised | 🟦 RO | 🟪 UI | 🟨 RW | 🟧 D |",
        "|---|---|---|---|---|---|---|",
    ]
    totals = [0] * 6
    for name in order:
        _, methods, events = classes[name]
        counts = _counts(methods | events, coverage.get(name, {}))
        totals = [a + b for a, b in zip(totals, counts)]
        lines.append(
            f"| [{name}](#{name.lower()}) | " + " | ".join(map(str, counts)) + " |"
        )
    lines.append("| **Total** | " + " | ".join(f"**{n}**" for n in totals) + " |")

    for name in order:
        is_service, methods, events = classes[name]
        recorded = coverage.get(name, {})
        lines += ["", f"## {name}", ""]
        for heading, names in (("Events", events), ("Methods", methods)):
            if not names:
                continue
            implemented, exercised = _counts(names, recorded)[:2]
            lines += [f"**{heading}**: {exercised} of {implemented} exercised", ""]
            lines += _grid(names, recorded)
            lines.append("")
        if lines[-1] == "":
            lines.pop()

    unknown = [
        f"{class_name}.{method}"
        for class_name, methods in sorted(coverage.items())
        for method in sorted(methods)
        if class_name not in classes
        or method not in classes[class_name][1] | classes[class_name][2]
    ]
    if unknown:
        lines += [
            "",
            "## Recorded, but not found in PySLOBS",
            "",
            "Calls the recorder saw that don't match a class's methods or events.",
            "",
        ]
        lines += [f"- `{name}`" for name in unknown]
    return "\n".join(lines) + "\n"


def main():
    coverage = {}
    if COVERAGE_JSON.exists():
        coverage = json.loads(COVERAGE_JSON.read_text())
    else:
        print(f"No {COVERAGE_JSON.name} yet: everything shows as not exercised.")
    OUTPUT.write_text(
        render(api_classes(scan(SOURCE_FILES)), coverage), encoding="utf-8"
    )
    print(f"Wrote {OUTPUT}")


if __name__ == "__main__":
    main()
