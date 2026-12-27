# SPDX-License-Identifier: Apache-2.0
"""Read and check an .f3x file (format: https://github.com/yksen/fit3-toolkit/blob/master/docs/f3x.md).

Only the container is checked. Nothing here says whether the code inside is safe or works."""
import struct
import zlib

FIRMWARE = "R390XXU0AZA3"
FW_ID = zlib.crc32(FIRMWARE.encode()) & 0xFFFFFFFF
HEADER = struct.Struct("<4sHHIIIII24s12s")
ICON = 64 + 32 * 64
MAX_IMAGE, MAX_RELOC = 0x8000, 0x2000
MAX_FILE = HEADER.size + ICON + MAX_IMAGE + MAX_RELOC


class Error(Exception):
    pass


def parse(data):
    """-> dict(name, size, icon) or Error with a sentence a person can act on"""
    if len(data) < HEADER.size + ICON or data[:4] != b"F3X1":
        raise Error("this is not an .f3x file")
    magic, version, flags, fw, image, app, reloc, crc, name, _ = HEADER.unpack_from(data)
    if version != 1 or flags:
        raise Error("this .f3x uses a format version the hub does not know")
    if fw != FW_ID:
        raise Error("this app was built for another firmware, the hub only runs apps for " + FIRMWARE)
    if not (16 <= image <= MAX_IMAGE and image % 4 == 0 and reloc <= MAX_RELOC and app % 4 == 0 and app + 20 <= image):
        raise Error("the sizes in the header are out of range")
    if len(data) != HEADER.size + ICON + image + reloc:
        raise Error("the file is cut off or has extra bytes at the end")
    body = data[HEADER.size:]
    if zlib.crc32(body) & 0xFFFFFFFF != crc:
        raise Error("the checksum does not match, the file is damaged")
    raw = name.rstrip(b"\0")
    if not raw or len(raw) > 23 or any(c < 32 or c > 126 for c in raw):
        raise Error("the app has no readable name")
    return {"name": raw.decode("ascii"), "size": len(data), "icon": body[:ICON]}


def icon_rgba(icon):
    """the 64 x 64 icon as RGBA bytes (16 colours, B G R A, the left pixel in the high nibble)"""
    pal = [(icon[i * 4 + 2], icon[i * 4 + 1], icon[i * 4], icon[i * 4 + 3]) for i in range(16)]
    out = bytearray()
    for b in icon[64:]:
        out += bytes(pal[b >> 4]) + bytes(pal[b & 15])
    return bytes(out)
