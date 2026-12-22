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
