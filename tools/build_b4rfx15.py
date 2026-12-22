#!/usr/bin/env python3
"""EOS 4.71-beta2 build 4 + a patched RFX-32 FPGA image (test build for the RFX pan glide) + the corrected RFX pan curve.

usage: build_b4rfx15.py BETA1.bin OUT.bin      (BETA1 = build/eos471_beta.bin)

Change 1, the card's FPGA image at 0x1149A4: data bit 15 is forced to 0 on writes to the voice
send registers (voice window 0x082xxxxx, address bit 11 set). EOS sets that bit only on note-on send writes, so the
card's chips then see note-on sends exactly like the tick writes.

The change, in the EPF6016's logic: the cell that buffers data bit 15 to the chips becomes D15 AND NOT (voice select AND
A11). A cell that was unused carries A11 to it over one free column line and one free row line. BITS lists the
configuration bits this flips; the check bits of each touched frame are recalculated.

Change 2 (revision r2), the RFX pan table at 0x10E794: a copy of the main outputs' table 0x61590 with its centre fix.
Build 4 had scaled it to -3 dB at centre on the assumption that the main outputs do the same. Measured on hardware, the
main outputs are 7.3 dB down at centre, which is what the stock RFX table gives too (issue #5).

Not for release: simulated only, not yet run on a card.
"""
import hashlib, os, struct, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import build_b4   # noqa: E402
import eos_lz     # noqa: E402

BASE, AT = 0x20000, 0x1149A4
MAIN_PAN, RFX_PAN, PAN_LEN = 0x61590, 0x10E794, 256      # pan tables, 128 words each
NAME = b'EOS 4.71-b2 b4 RfxB15 r2'
SIZE, HEAD, FRAME, DATA = 32385, 376, 376, 367     # file bytes; header, frame and data bits
# configuration bits to flip: (frame, bit)
BITS = [
        (160, 229), (160, 238), (160, 240), (160, 241), (161, 240), (161, 241), (162, 240),
        (162, 241), (163, 236), (163, 238), (163, 240), (163, 241), (166, 238), (228, 237),
        (231, 227), (471, 238), (471, 239), (496, 128), (500, 122), (500, 130), (503, 124),
        (503, 128), (503, 135), (558, 125), (563, 135), (563, 234)]


def patch_fpga(blob):
    """flip BITS and recalculate the 8 check bits of the frames they are in (bits are stored LSB first)"""
    b = [x >> i & 1 for x in blob for i in range(8)]
    for f, o in BITS:
        b[HEAD + f * FRAME + o] ^= 1
    for f in {f for f, _ in BITS}:
        p, s = HEAD + f * FRAME, 0
        for x in b[p:p + DATA]:
            s = (s << 1 & 255) ^ (0x11 if (s >> 7) ^ x else 0)
        s ^= 60
        b[p + DATA:p + DATA + 8] = [s >> 7 - i & 1 for i in range(8)]
    return bytes(sum(b[i + j] << j for j in range(8)) for i in range(0, len(b), 8))


def build(base, out):
    syms = build_b4.build(base, out)
    img = bytearray(open(out, 'rb').read())
    stock = bytes(img[AT - BASE:AT - BASE + SIZE])
    if hashlib.sha1(stock).hexdigest()[:12] != 'fb04e0b5229f':
        raise SystemExit('RFX FPGA image at 0x1149A4 is not stock')
    new = patch_fpga(stock)
    img[AT - BASE:AT - BASE + len(new)] = new
    img[RFX_PAN - BASE:RFX_PAN - BASE + PAN_LEN] = img[MAIN_PAN - BASE:MAIN_PAN - BASE + PAN_LEN]
    img[0x18:0x30] = NAME.ljust(24, b' ')
    struct.pack_into('>II', img, 4, 0, 0xffffffff)
    c = eos_lz.csum(img)
    struct.pack_into('>II', img, 4, c, c ^ 0xffffffff)
    open(out, 'wb').write(img)
    print(f'{out}: checksum {c:08x}; name {NAME.decode()!r}; {sum(a != b for a, b in zip(stock, new))} FPGA bytes changed')
    return syms


if __name__ == '__main__':
    build(sys.argv[1], sys.argv[2])
