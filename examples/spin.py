"""
Spin each element in the active scene, 360 degrees.

Whatever stops it (the end, an error, or Ctrl-C), it puts every item back
where it started. Press Ctrl-C a second time to stop without doing that.
"""

import asyncio
import logging
import math

from pyslobs import (
    BusyError,
    ITransform,
    IVec2,
    ScenesService,
    SlobsConnection,
    config_from_ini_else_stdin,
)


class Spinnable:
    """Perform the necessary trigonometry to make the item spin around
    its centre, rather than spin around the top-left corner.

    You need to know:
        * The origin is in the top-left.
        * The shape is rotated before it is positioned.
        * The shape is rotated CLOCKWISE in DEGREES around its top left
          corner

    This computes the angle (in radians) between the top edge and the
    line the connects the top left to the centre.

    It adds the new angle to it to find how far away the centre would have
    moved by the rotation, and then offsets the position by that amount
    to compensate.
    """

    def __init__(self, item, transform, size):

        self.item = item
        self.original_transform = transform
        self.original_size = size
        self.center = (
            int(size[0] * transform.scale.x / 2),
            int(size[1] * transform.scale.y / 2),
        )
        self.hypotenuse_len = math.sqrt(self.center[0] ** 2 + self.center[1] ** 2)
        self.original_center_angle_rad = math.atan(self.center[1] / self.center[0])

    def new_transform(self, angle_deg):
        rotate_angle_rad = math.tau * angle_deg / 360
        new_center_angle_rad = self.original_center_angle_rad + rotate_angle_rad
        new_centre_from_original = (
            math.cos(new_center_angle_rad) * self.hypotenuse_len,
            math.sin(new_center_angle_rad) * self.hypotenuse_len,
        )
        offset = (
            self.center[0] - new_centre_from_original[0],
            self.center[1] - new_centre_from_original[1],
        )

        result = ITransform(
            crop=self.original_transform.crop,
            scale=self.original_transform.scale,
            position=IVec2(
                x=self.original_transform.position.x + offset[0],
                y=self.original_transform.position.y + offset[1],
            ),
            rotation=self.original_transform.rotation + angle_deg,
        )
        return result


async def restore(spinnables):
    """Put the items back where they started.

    Waits while Streamlabs Desktop is busy (e.g. someone is dragging an item
    in its editor), because it refuses every request until then.
    """
    for spinnable in spinnables:
        while True:
            try:
                await spinnable.item.set_transform(spinnable.original_transform)
                break
            except BusyError:
                logging.info("Streamlabs Desktop is busy; waiting to restore.")
                await asyncio.sleep(0.5)


async def spin(conn):
    spinnables = []
    try:
        ss = ScenesService(conn)
        active_scene = await ss.active_scene()

        # Gather all the items in the scene, and create a Spinnable for each
        # to do all the trig.
        for item in await active_scene.get_items():
            source = await item.get_source()
            # Some items have no size, so can't be spun
            if source.width and source.height:
                spinnables.append(
                    Spinnable(item, item.transform, (source.width, source.height))
                )

        for rotate_angle_deg in range(360 + 1):
            for spinnable in spinnables:
                await spinnable.item.set_transform(
                    spinnable.new_transform(rotate_angle_deg)
                )
    finally:
        # Even if it stopped part-way (an error, or Ctrl-C), never leave the
        # items half-spun.
        await restore(spinnables)
        conn.close()


async def main():
    conn = SlobsConnection(config_from_ini_else_stdin())

    # A separate task, not asyncio.gather: Ctrl-C cancels only the main task,
    # so this keeps reading replies while spin() restores the items.
    background = asyncio.create_task(conn.background_processing())
    try:
        await spin(conn)
    finally:
        await background


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        # asyncio.run raises this after a Ctrl-C, once main() has finished.
        pass
