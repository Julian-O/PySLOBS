import asyncio
import logging
import sys

from pyslobs import SlobsConnection, config_from_ini_else_stdin

# With this on the command line, record which methods the exercise calls
# (see coverage_recorder.py). Without it, nothing is recorded.
RECORD_COVERAGE_FLAG = "--record-coverage"


async def closing_exercise(conn, exercise):
    await exercise(conn)
    conn.close()


async def connect_and_wait(exercise, recorder=None) -> None:
    conn = SlobsConnection(config_from_ini_else_stdin())
    if recorder:
        recorder.install(conn)
    await asyncio.gather(conn.background_processing(), closing_exercise(conn, exercise))


def run_exercise(exercise):
    logging.basicConfig(level=logging.INFO)
    recorder = None
    if RECORD_COVERAGE_FLAG in sys.argv[1:]:
        try:
            from coverage_recorder import CoverageRecorder, kind_of
        except ModuleNotFoundError:
            # Imported as tests.live.runexercise, from the repo root.
            from tests.live.coverage_recorder import CoverageRecorder, kind_of

        recorder = CoverageRecorder(default_kind=kind_of(exercise.__name__))
    try:
        asyncio.run(connect_and_wait(exercise, recorder))
    finally:
        if recorder:
            recorder.save()
            print(f"Coverage recorded in {recorder.path}")
