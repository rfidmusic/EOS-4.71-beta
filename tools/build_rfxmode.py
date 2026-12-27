#!/usr/bin/env python3
"""EOS 4.71-beta2 build 4 r2 with switchable RFX send writes (patches/rfxmode/rfxmode.s). Test build, not for release.

usage: build_rfxmode.py B4R2.bin OUT.bin     (B4R2 = build/eos471_beta2_b4r2.bin, checksum 0885e602; run from eos47/)
"""
import os, struct, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE, 'tools']
import eos_lz   # noqa: E402

BIN, BASE, NAME = '/opt/homebrew/bin/m68k-elf-', 0x20000, b'EOS 4.71-b2 b4 RfxMode'
SRC = os.path.join(os.path.dirname(HERE), 'patches', 'rfxmode', 'rfxmode.s')
# section: start, end, first bytes expected there
PLACES = {'.park': (0x20030, 0x20080, bytes(80)),
          '.hook': (0x10E3D0, 0x10E3EA, bytes.fromhex('323c8000302d0006808680813880302d00088085808139400002')),
          '.sp': (0x1948F4, 0x19497C, bytes.fromhex('2f0d2f0c286f000c4bec0208')),
          '.rfxp': (0x1D8F3A, 0x1D8FF8, bytes.fromhex('41f91029e390'))}
CALL, DESC = 0x10DD18, 0x25AF4               # jsr 0x10E970 in the voice end; SysEx parameter 195


def build(base, out):
    img = bytearray(open(base, 'rb').read())
    if eos_lz.csum(img) != 0x0885E602: raise SystemExit('base is not build 4 r2')
    def put(a, new, old=None):
        if old is not None and img[a - BASE:a - BASE + len(old)] != old: raise SystemExit(f'{a:#x} is not as expected')
        img[a - BASE:a - BASE + len(new)] = new
    with tempfile.TemporaryDirectory() as td:
        run = lambda *a: subprocess.run([BIN + a[0], *a[1:]], check=True, cwd=td, capture_output=True, text=True).stdout
        run('as', '-mcpu=5206e', '-o', 'r.o', SRC)
        run('ld', *(f'--section-start={s}=0x{p[0]:X}' for s, p in PLACES.items()), '-e', '0', '-o', 'r.elf', 'r.o')
        sym = {n: int(a, 16) for a, _, n in (x.split() for x in run('nm', 'r.elf').splitlines())}
        for s, (a, e, old) in PLACES.items():
            run('objcopy', '-O', 'binary', '-j', s, 'r.elf', 'r.bin'); code = open(os.path.join(td, 'r.bin'), 'rb').read()
            if len(code) > e - a: raise SystemExit(f'{s}: {len(code)} bytes > {e - a}')
            put(a, code + b'\x4e\x71' * ((e - a - len(code)) // 2), old); print(f'{s:6s} {len(code)}/{e - a} bytes at {a:#x}')
    put(CALL, b'\x4e\xb9' + struct.pack('>I', PLACES['.park'][0]), bytes.fromhex('4eb90010e970'))
    if struct.unpack_from('>II', img, DESC + 0x1A - BASE) != (sym['xp_get'], sym['xp_set']): raise SystemExit('probe entry points moved')
    img[0x18:0x30] = NAME.ljust(24, b' ')
    struct.pack_into('>II', img, 4, 0, 0xFFFFFFFF); c = eos_lz.csum(img); struct.pack_into('>II', img, 4, c, c ^ 0xFFFFFFFF)
    open(out, 'wb').write(img); print(f'{out}: checksum {c:08x}, name {NAME.decode()!r}')


if __name__ == '__main__': build(*sys.argv[1:3])
