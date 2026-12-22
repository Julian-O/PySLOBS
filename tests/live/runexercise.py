import asyncio
import logging

from pyslobs import SlobsConnection, config_from_ini_else_stdin


async def closing_exercise(conn, exercise):
    await exercise(conn)
    conn.close()


async def connect_and_wait(exercise) -> None:
    conn = SlobsConnection(config_from_ini_else_stdin())
    await asyncio.gather(conn.background_processing(), closing_exercise(conn, exercise))


def run_exercise(exercise):
    logging.basicConfig(level=logging.INFO)
    asyncio.run(connect_and_wait(exercise))
