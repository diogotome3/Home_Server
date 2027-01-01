#!/usr/bin/env python3
"""Play a Govee app scene (e.g. "Sunrise") on a lamp over the LAN API.

The Home Assistant integration only offers the scenes stored in the lamp's
firmware. Other scenes are animations that the Govee app uploads to the lamp.
This script downloads them once and then sends them locally.

  govee_scene.py fetch H6022 Sunrise     save the scenes with this name
  govee_scene.py fetch H6022 ""          save every scene of the model
  govee_scene.py list                    show the saved scenes
  govee_scene.py send LAMP [SCENE]       play one (LAN only), by name or
                                         number (default: the first saved)

LAMP is the lamp's MAC address (aa:bb:cc:dd:ee:ff) or its IP. The MAC keeps
working when the router gives the lamp another IP.
"""
import base64
import json
import pathlib
import socket
import sys
import urllib.request

LIBRARY = "https://app2.govee.com/appsku/v1/light-effect-libraries?sku="
SCENE_FILE = pathlib.Path(__file__).with_name("govee_scene.json")
HEADERS = {"AppVersion": "6.5.02",
           "User-Agent": "GoveeHome/6.5.02 (com.ihoment.GoVeeSensor; build:2; iOS 17.0.0)"}
LAMP_PORT = 4003
ARP_TABLE = pathlib.Path("/proc/net/arp")

# Some models need the start of the animation data rewritten before sending:
# {model: {first bytes in the library: bytes to send instead}}.
# H6022 values from https://github.com/AlgoClaw/Govee
PREFIXES = {"H6022": {b"\x41": b"\x58\x5a", b"\x00": b"\x04"}}


def frame(data: bytes) -> bytes:
    """Pad to 19 bytes and append the XOR checksum."""
    data = data.ljust(19, b"\x00")
    checksum = 0
    for byte in data:
        checksum ^= byte
    return data + bytes([checksum])


def adapt(sku: str, param: bytes) -> bytes:
    """Animation data in the form this model expects."""
    if not param:
        return b""
    if sku not in PREFIXES:
        return b"\x02" + param
    for old, new in PREFIXES[sku].items():
        if param.startswith(old):
            return new + param[len(old):]
    return param


def encode(code: int, param: bytes) -> list[bytes]:
    """Animation data in numbered frames, then the frame that starts it."""
    frames = []
    if param:
        data = bytearray([0xA3, 0x00, 0x01, 0x00])
        lines, last_marker = 0, 1
        for byte in param:
            if len(data) % 19 == 0:
                lines += 1
                data.append(0xA3)
                last_marker = len(data)
                data.append(lines)
            data.append(byte)
        data[last_marker] = 0xFF
        data[3] = lines + 1
        frames = [frame(bytes(data[i:i + 19])) for i in range(0, len(data), 19)]
    frames.append(frame(b"\x33\x05\x04" + code.to_bytes(2, "little")))
    return frames


def saved() -> list[dict]:
    return json.loads(SCENE_FILE.read_text()) if SCENE_FILE.exists() else []


def show() -> None:
    for number, scene in enumerate(saved(), 1):
        print(number, scene["name"])


def pick(wanted: str) -> dict:
    """Saved scene with this number or name."""
    for number, scene in enumerate(saved(), 1):
        if wanted == str(number) or wanted.lower() == scene["name"].lower():
            return scene
    sys.exit(f"Scene {wanted!r} is not saved")


def fetch(sku: str, name: str) -> None:
    request = urllib.request.Request(LIBRARY + sku, headers=HEADERS)
    with urllib.request.urlopen(request, timeout=20) as response:
        library = json.load(response)
    found = []
    for category in library["data"]["categories"]:
        for scene in category["scenes"]:
            if name.lower() not in scene["sceneName"].lower():
                continue
            for effect in scene["lightEffects"]:
                if not effect.get("sceneCode"):
                    continue
                found.append({
                    "name": " ".join(f"{scene['sceneName']} {effect.get('scenceName') or ''}".split()),
                    "code": effect["sceneCode"],
                    "param": base64.b64encode(adapt(
                        sku, base64.b64decode(effect.get("scenceParam") or ""))).decode(),
                })
    if not found:
        sys.exit(f"No scene called {name!r} for {sku}")
    # Keep the scenes already saved, in the same order; replace repeated names.
    scenes = {scene["name"]: scene for scene in saved() + found}
    SCENE_FILE.write_text(json.dumps(list(scenes.values()), indent=2))
    show()


def addresses(lamp: str) -> list[str]:
    """IPs of the lamp: looked up by MAC in the ARP table, or the IP given.

    Home Assistant polls the lamp every 30 seconds, so it is always in the
    table of the host (the container must use network_mode: host).
    """
    if lamp.count(":") != 5:
        return [lamp]
    rows = [line.split() for line in ARP_TABLE.read_text().splitlines()[1:]]
    found = [row[0] for row in rows if row[3].lower() == lamp.lower()]
    if not found:
        sys.exit(f"No device with MAC {lamp} in the ARP table")
    return found


def send(lamp: str, wanted: str) -> None:
    scene = pick(wanted)
    frames = encode(scene["code"], base64.b64decode(scene["param"]))
    message = {"msg": {"cmd": "ptReal", "data": {
        "command": [base64.b64encode(f).decode() for f in frames]}}}
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        for ip in addresses(lamp):
            sock.sendto(json.dumps(message, separators=(",", ":")).encode(), (ip, LAMP_PORT))


if __name__ == "__main__":
    args = sys.argv[1:]
    if len(args) == 3 and args[0] == "fetch":
        fetch(args[1], args[2])
    elif args == ["list"]:
        show()
    elif len(args) in (2, 3) and args[0] == "send":
        send(args[1], args[2] if len(args) == 3 else "1")
    else:
        sys.exit(__doc__)
