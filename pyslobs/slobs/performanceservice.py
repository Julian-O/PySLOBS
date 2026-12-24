from ..apibase import SlobsService
from .typedefs import IPerformanceState


class PerformanceService(SlobsService):
    async def get_model(self):
        response = await self._connection.command("getModel", self._prepared_params())
        # The API docs give every value as a number, but any of them can be
        # missing or null, e.g. bandwidth and dropped frames while nothing is
        # streaming. Streamlabs Desktop's own display treats them as 0; here
        # they are None, meaning "no reading".
        return IPerformanceState(
            cpu=response.get("CPU"),
            bandwidth=response.get("bandwidth"),
            frame_rate=response.get("frameRate"),
            number_dropped_frames=response.get("numberDroppedFrames"),
            percentage_dropped_frames=response.get("percentageDroppedFrames"),
        )
