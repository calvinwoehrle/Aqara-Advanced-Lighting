"""T1 Tower ZCL command. Imported only by the ZHA backend."""

import asyncio

from homeassistant.exceptions import HomeAssistantError
from zigpy import types as t
from zigpy.zcl import Cluster, foundation
from zigpy.zcl.clusters.general import LevelControl

from .const import T1_TOWER_LEVEL_RESTORE_DELAY
from .quirks import AQARA_MANUFACTURER_CODE


class SetTowerScene(foundation.CommandSchema):
    """Manufacturer command 0x0A on the lamp's scene cluster."""

    scene: t.LongOctetString


async def send_tower_frame(cluster: Cluster, frame: bytes) -> None:
    """Use the native cluster without replacing ZHA's quirk or light entity."""
    level = cluster.endpoint.in_clusters[LevelControl.cluster_id]
    values, failures = await level.read_attributes(["current_level"], allow_cache=True)
    brightness = values.get("current_level")
    if brightness not in range(255):
        raise HomeAssistantError(f"Cannot preserve Tower brightness: {brightness!r} ({failures})")

    await cluster.request(
        False, 0x0A, SetTowerScene, frame, manufacturer=AQARA_MANUFACTURER_CODE,
        expect_reply=False, disable_default_response=True, ask_for_ack=True,
    )
    if 0 < brightness < 254:
        # Loading a scene resets the lamp to full brightness.
        await asyncio.sleep(T1_TOWER_LEVEL_RESTORE_DELAY)
        await level.command(
            LevelControl.ServerCommandDefs.move_to_level.id, brightness, 0, 0, 0,
            expect_reply=False, disable_default_response=True, ask_for_ack=True,
        )
