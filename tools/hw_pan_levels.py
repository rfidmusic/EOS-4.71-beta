#!/usr/bin/env python3
"""Main-output pan law at several voice volumes (preset 004 "RFX Pan Sine" from EOS Pan Test, MIDI channel 1).
usage: hw_pan_levels.py OUT.json [VOL ...]      E4 Main outs on Quantum 2626 inputs 19/20
Edits only the preset's edit buffer (voice volume id 39, pan id 40) and puts both back at the end."""
import json, sys, time
import mido, numpy as np, sounddevice as sd

PORT, FS, KEY = '828mk3 Hybrid MIDI Port', 48000, 72
PANS = [-64, -48, -32, -16, -8, 0, 8, 16, 32, 48, 63]
vols = [int(v) for v in sys.argv[2:]] or [10, 0, -12, -24]
dev = next(i for i, d in enumerate(sd.query_devices()) if 'Quantum' in d['name'])
i, o = mido.open_input(PORT), mido.open_output(PORT)


def w14(v):
    return [v & 127, v >> 7 & 127]


def put(pid, v):
    o.send(mido.Message('sysex', data=[0x18, 0x21, 1, 0x55, 1, 2, *w14(pid), *w14(v & 0x3fff), 0x7f]))
    time.sleep(.06)


def get(pid):
    for _ in i.iter_pending():
        pass
    o.send(mido.Message('sysex', data=[0x18, 0x21, 1, 0x55, 2, 1, *w14(pid)]))
    e = time.time() + 1
    while time.time() < e:
        for m in i.iter_pending():
            if m.type == 'sysex' and list(m.data[4:8]) == [1, 2, *w14(pid)]:
                v = m.data[8] | m.data[9] << 7
                return v - 0x4000 if v >= 0x2000 else v
        time.sleep(.003)
    sys.exit(f'no answer for id {pid}')


o.send(mido.Message('program_change', program=4)); time.sleep(.2)
put(223, 4); put(224, -1); put(225, 0)     # edit preset 4, no link, voice 0
v0, p0 = get(39), get(40); print('preset', get(223), 'voice', get(225), 'volume', v0, 'pan', p0)
rows = []
try:
    for vol in vols:
        put(39, vol)
        for pan in PANS:
            put(40, pan)
            assert (get(39), get(40)) == (vol, pan)
            time.sleep(.1)
            x = sd.rec(int(.75 * FS), samplerate=FS, channels=26, device=dev)
            time.sleep(.05); o.send(mido.Message('note_on', note=KEY, velocity=100)); sd.wait()
            o.send(mido.Message('note_off', note=KEY)); s = x[int(.4 * FS):int(.72 * FS), 18:20]
            l, r = (20 * np.log10(np.sqrt((s ** 2).mean(0)) + 1e-12)).tolist()
            rows.append(dict(vol=vol, pan=pan, l=round(l, 2), r=round(r, 2), peak=round(float(abs(s).max()), 4)))
        q = {a['pan']: a for a in rows if a['vol'] == vol}
        print(f'vol {vol:+3d}: hard L {q[-64]["l"]:.2f} R {q[63]["r"]:.2f} | centre {q[0]["l"]:.2f} = {q[0]["l"]-q[-64]["l"]:+.2f} | L-R',
              ' '.join(f'{p}:{a["l"]-a["r"]:+.2f}' for p, a in q.items()), flush=True)
finally:
    put(39, v0); put(40, p0); print('restored', get(39), get(40))
    json.dump(rows, open(sys.argv[1], 'w'), indent=0)
