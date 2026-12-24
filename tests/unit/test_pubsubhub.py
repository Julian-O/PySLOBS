import asyncio
import warnings

from pyslobs.pubsubhub import PubSubHub


def test_subscribing_and_publishing_raise_no_deprecation_warning():
    # asyncio.iscoroutinefunction is deprecated from Python 3.14 (removed
    # in 3.16); subscribe() and publish() used it. Only fails on 3.14 or
    # later.
    async def body():
        hub = PubSubHub()
        received = []

        async def callback(key, message):
            received.append((key, message))

        with warnings.catch_warnings():
            warnings.simplefilter("error", DeprecationWarning)
            await hub.subscribe("key", callback)
            await hub.publish("key", "message")
        await asyncio.sleep(0)  # Let the delivery task run.
        assert received == [("key", "message")]

    asyncio.run(body())
