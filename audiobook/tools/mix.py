"""Mix Part One of the Doyers Street audiobook: the recorded lines on a timeline with the game's score, room
ambiences and effects at the script's cues; characters get a touch of room, the narrator and Matt's thoughts stay
dry and close, the radio is filtered. Masters each chapter to -18 LUFS / -2 dBTP and writes 192 kbps MP3s.
python3 mix.py [chapter ...]"""
import json, os, subprocess, sys
import numpy as np
from scipy import signal

SR = 44100
G = '/home/user/mattlong/site-artifact/'
S = json.load(open('segs.json'))
_cache = {}


def load(f, mono=False):
    k = (f, mono)
    if k not in _cache:
        raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', f, '-f', 'f32le', '-ac', '1' if mono else '2', '-ar', str(SR), '-'], capture_output=True).stdout
        a = np.frombuffer(raw, np.float32).copy()
        _cache[k] = a if mono else a.reshape(-1, 2)
    return _cache[k]


db = lambda x: 10 ** (x / 20)


def rms_active(a):
    c = np.concatenate([[0], np.cumsum(a.astype(np.float64) ** 2)]); e = np.sqrt((c[2205:] - c[:-2205]) / 2205); act = e[e > db(-45)]
    return np.sqrt(np.mean(act ** 2)) if len(act) else 1e-4


def trim(a, pad=0.04):
    e = np.abs(a) > db(-48); idx = np.where(e)[0]
    if not len(idx): return a
    return a[max(0, idx[0] - int(pad * SR)): idx[-1] + int(pad * 1.5 * SR)]


# a small room for the characters (the narrator is the book's voice: dry)
rng = np.random.default_rng(7); t = np.arange(int(0.32 * SR)) / SR
IR = rng.standard_normal(len(t)) * np.exp(-t / 0.07); IR[:int(0.012 * SR)] = 0; IR /= np.sqrt(np.sum(IR ** 2))
BP = signal.butter(4, [380, 3200], 'bandpass', fs=SR, output='sos')


def voice(s):
    a = trim(load(s['file'], mono=True))
    a = a * (db(-20) / rms_active(a))                       # every line at the same spoken level
    sp = s['sp']
    if sp == 'RADIO ANNOUNCER':
        a = np.tanh(signal.sosfilt(BP, a) * 3) / 3 * db(-9)  # a cheap set across the room
    elif sp not in ('NARRATOR', 'MATT_T'):
        a = a + signal.fftconvolve(a, IR)[:len(a)] * db(-17)
    if sp == 'MATT_T':
        a = a * db(-1.5)                                     # thoughts: close and a touch quieter
    return a


def fx(name, gain=0, start=0.0, dur=None, fade_in=0.02, fade_out=0.4):
    a = load(name if name.startswith('/') or name.startswith('sfx-') else G + name)
    a = a[int(start * SR):]
    if dur: a = a[:int(dur * SR)]
    a = a * db(gain); n = len(a)
    fi, fo = int(fade_in * SR), int(min(fade_out * SR, n // 2))
    env = np.ones(n); env[:fi] = np.linspace(0, 1, fi) if fi else env[:fi]
    if fo: env[-fo:] = np.linspace(1, 0, fo)
    return a * env[:, None]


# ---- the plan: what plays at each cue (game sound library and score)
def cue_plan(s):
    c = s['cue'].lower()
    if s['kind'] == 'music':
        if 'muted trumpet, alone' in c: return dict(music='music/the-desk-lamp.mp3', at=0, length=34, lead=6.0, open=True)
        if 'returns, briefly' in c: return dict(music='music/the-desk-lamp.mp3', at=0, length=11, lead=8.5)
        if 'low phrase on the bass' in c: return dict(music='music/pawnshop-ticking.mp3', at=0, length=9, lead=6.0)
        if c.startswith('transition'): return dict(music='music/tea-house-melody.mp3', at=0, length=9, lead=6.0)
        if 'under the rain' in c: return dict(music='music/rain-on-the-78.mp3', at=0, length=14, lead=11.0)
        if "matt's theme" in c: return dict(music='music/the-desk-lamp.mp3', at=60, length=30, lead=26.0)
    if 'radiator' in c: return dict(sfx=[('sfx-radiator.mp3', -6, 0, None, 0)], adv=2.6)
    if 'fist on the door' in c: return dict(sfx=[('sfx/knock.mp3', -3, 0, None, 0), ('sfx/knock.mp3', -3, 0, None, 1.0)], adv=2.6)
    if 'opens without a knock' in c: return dict(sfx=[('sfx/door.mp3', -6, 0, 2.6, 0)], adv=1.8)
    if 'heels on the stairs' in c: return dict(sfx=[('sfx/steps-wood.mp3', -10, 0, 4.0, 0), ('sfx/door.mp3', -20, 0, 2.5, 3.6)], adv=5.2)
    if 'murmur of a tea house' in c: return dict(sfx=[('sfx/steps-wood.mp3', -12, 0, 2.0, 0), ('sfx/shop-bell.mp3', -6, 0, None, 1.9), ('sfx/abacus.mp3', -14, 0, None, 3.4)], bed='sfx/bed-tea-chatter.mp3', adv=3.6)
    if 'dripping water' in c: return dict(bed='sfx/bed-alley.mp3', bedgain=-2, adv=3.2)
    if 'third avenue el' in c: return dict(sfx=[('sfx/el-train.mp3', -4, 0, 9.0, 0), ('sfx/bowery-voices.mp3', -16, 0, None, 2.0)], bed='sfx/bed-street.mp3', adv=4.5)
    if 'shuffling footsteps' in c: return dict(sfx=[('sfx/steps-wood.mp3', -16, 0, 2.6, 0)], adv=2.2)
    if 'tea house bell' in c: return dict(sfx=[('sfx/shop-bell.mp3', -6, 0, None, 0), ('sfx/abacus.mp3', -14, 0, None, 1.5)], bed='sfx/bed-tea-chatter.mp3', adv=2.4)
    if 'heavy rain on a window' in c: return dict(bed='sfx/bed-rain.mp3', bedgain=1, radio=True, adv=3.5)
    if "woman's heels" in c: return dict(sfx=[('sfx/steps-wood.mp3', -14, 0, 4.5, 0)], adv=4.6)
    if 'two knocks, light' in c: return dict(sfx=[('sfx/knock.mp3', -8, 0, None, 0)], adv=1.6)
    if 'rain louder for a moment' in c: return dict(sfx=[('sfx/door.mp3', -7, 0, 3.0, 0), ('sfx/bed-rain.mp3', -4, 0, 2.6, 0.2)], adv=2.2)
    if 'street door. rain' in c: return dict(sfx=[('sfx/door.mp3', -16, 0, 2.5, 0), ('sfx/car-horn.mp3', -22, 0, None, 1.8)], adv=2.8)
    raise ValueError('no plan for cue: ' + s['cue'])


def gap(prev, cur):
    if prev is None: return 0
    if prev['kind'] in ('head', 'chapter'): return 1.4
    if prev['sp'] == cur['sp'] == 'NARRATOR': return 0.55
    if 'NARRATOR' in (prev['sp'], cur['sp']): return 0.5
    return 0.42                                            # dialogue: quick back and forth


def render(chap):
    segs = [s for s in S if s.get('chap') == chap or (chap == 1 and s['kind'] == 'head')]
    # a music cue straight after the chapter heading opens the chapter: it starts before the titles
    order = list(segs)
    for i, s in enumerate(order):
        if s['kind'] == 'music' and i > 0 and order[i - 1]['kind'] == 'chapter':
            j = i - 1
            while j > 0 and order[j - 1]['kind'] in ('head', 'chapter'): j -= 1
            order.insert(j, order.pop(i))
    total = int(25 * 60 * SR); V = np.zeros((total, 2), np.float32); FX = np.zeros_like(V); MU = np.zeros_like(V); BED = np.zeros_like(V)
    speech = np.zeros(total, bool)
    t = 1.0; prev = None; beds = []; radio_on = None
    for s in order:
        if s['kind'] in ('sfx', 'music'):
            p = cue_plan(s); t += 0.35
            if 'music' in p:
                m = fx(p['music'], -14, p['at'], p['length'], fade_in=0.05 if p['at'] == 0 else 1.5, fade_out=4.0)
                i0 = int(t * SR); MU[i0:i0 + len(m)] += m[:max(0, total - i0)]
                t += p['lead']; prev = None
                if p.get('open'): t = max(t, 1.0)
            for (f, g, st, du, dt) in p.get('sfx', []):
                a = fx(f, g, st, du); i0 = int((t + dt) * SR); FX[i0:i0 + len(a)] += a
            if 'bed' in p: beds.append((t, p['bed'], p.get('bedgain', 0)))
            if p.get('radio'): radio_on = t
            t += p.get('adv', 0); prev = None
            continue
        if s.get('text') is None: continue
        t += gap(prev, s)
        a = voice(s); i0 = int(t * SR)
        V[i0:i0 + len(a)] += a[:, None]; speech[i0:i0 + len(a)] = True
        if s['kind'] == 'chapter' and chap > 1 and prev is None: pass
        if radio_on is not None and 'turned it off' in s['text']:
            # the radio: dance band between stations, low, under the start of the scene, clicked off here
            ra = load(G + 'sfx/radio_dance_band.mp3'); ra = np.tanh(np.stack([signal.sosfilt(BP, ra[:, c]) for c in range(2)], 1) * 2) / 2
            r0, r1 = int(radio_on * SR), int((t + 2.6) * SR); reps = int(np.ceil((r1 - r0) / len(ra))) + 1
            loop = np.concatenate([ra] * reps)[:r1 - r0] * db(-25); loop[-int(0.05 * SR):] *= np.linspace(1, 0, int(0.05 * SR))[:, None]
            FX[r0:r1] += loop; sw = fx('sfx/switch.mp3', -10); FX[r1:r1 + len(sw)] += sw; radio_on = None
        t += len(a) / SR; prev = s
    end = t + 2.0
    # music cue at the chapter's end rings out
    tail = np.where(np.abs(MU).max(1) > 1e-4)[0]
    if len(tail): end = max(end, tail[-1] / SR + 0.5)
    n = int(end * SR)
    # beds: each scene's room tone, looped with a crossfade, crossfading into the next scene
    for k, (b0, f, g) in enumerate(beds):
        b1 = beds[k + 1][0] if k + 1 < len(beds) else end
        src = load(G + f); i0, i1 = int(max(0, b0 - 1.0) * SR), int(min(end, b1 + 1.5) * SR); L = i1 - i0; out = np.zeros((L, 2), np.float32); pos = 0; xf = int(1.5 * SR)
        while pos < L:
            seg = src[:min(len(src), L - pos)].copy()
            if pos: seg[:xf] *= np.linspace(0, 1, min(xf, len(seg)))[:, None]
            if len(seg) > xf: seg[-xf:] *= np.linspace(1, 0, xf)[:, None]
            out[pos:pos + len(seg)] += seg
            if len(seg) <= xf or pos + len(seg) >= L: break
            pos += len(seg) - xf
        env = np.ones(L); f2 = int(1.5 * SR); env[:f2] = np.linspace(0, 1, f2); env[-f2:] = np.minimum(env[-f2:], np.linspace(1, 0, f2))
        BED[i0:i1] += out * env[:, None] * db(-24 + g)
    if chap == 1:   # the office before the tea house: the radiator room tone
        pass
    # ducking: music and beds dip under the voices (smoothed side-chain)
    w = int(0.25 * SR); cs = np.concatenate([[0], np.cumsum(speech[:n].astype(np.float64))]); sc = ((cs[np.minimum(np.arange(n) + w // 2, n)] - cs[np.maximum(np.arange(n) - w // 2, 0)]) / w).astype(np.float32)
    sc = np.minimum(1, signal.sosfiltfilt(signal.butter(1, 2, fs=SR, output='sos'), sc))
    duck_mu = db(-13) ** sc; duck_bed = db(-5) ** sc
    mix = V[:n] + FX[:n] + MU[:n] * duck_mu[:, None] + BED[:n] * duck_bed[:, None]
    tmp = f'mix-ch{chap}.wav'; out = f'part1-ch{chap}.mp3'
    import wave
    pcm = (np.clip(mix, -1, 1) * 32767).astype(np.int16)
    with wave.open(tmp, 'wb') as w: w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes(pcm.tobytes())
    titles = {1: 'Love Letter from the Landlord', 2: 'The Pawn Ticket', 3: 'The Woman in the Rain'}
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', tmp, '-af', 'loudnorm=I=-18:TP=-2:LRA=11', '-ar', str(SR), '-c:a', 'libmp3lame', '-b:a', '192k',
                    '-metadata', f'title=Part One, Chapter {chap}: {titles[chap]}', '-metadata', 'album=Doyers Street: Part One, Rent Day', '-metadata', 'artist=Doyers Street full-cast audiobook',
                    '-metadata', f'track={chap}', out], check=True)
    os.remove(tmp); print(out, round(end / 60, 2), 'min')


if __name__ == '__main__':
    for c in (sys.argv[1:] or ['1', '2']): render(int(c))
