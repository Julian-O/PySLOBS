import asyncio

from fakes import connected, result
from pyslobs import PerformanceService
from pyslobs.slobs.typedefs import IPerformanceState


def test_get_model_reads_each_field():
    reply = {
        "CPU": 1,
        "bandwidth": 2,
        "frameRate": 3,
        "numberDroppedFrames": 4,
        "percentageDroppedFrames": 5,
    }

    async def body():
        async with connected(lambda method, params: result(reply)) as (
            connection,
            fake,
        ):
            state = await PerformanceService(connection).get_model()
            assert fake.sent == [
                ("getModel", {"resource": "PerformanceService", "args": []})
            ]
            return state

    assert asyncio.run(body()) == IPerformanceState(
        cpu=1,
        bandwidth=2,
        frame_rate=3,
        number_dropped_frames=4,
        percentage_dropped_frames=5,
    )


def test_get_model_gives_none_for_missing_and_null_values():
    # e.g. while nothing is streaming.
    reply = {"CPU": 7, "bandwidth": None, "frameRate": 30}

    async def body():
        async with connected(lambda method, params: result(reply)) as (
            connection,
            _,
        ):
            return await PerformanceService(connection).get_model()

    assert asyncio.run(body()) == IPerformanceState(
        cpu=7,
        bandwidth=None,
        frame_rate=30,
        number_dropped_frames=None,
        percentage_dropped_frames=None,
    )
