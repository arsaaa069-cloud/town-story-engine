# python audio_tools/mix.py [total_seconds]   run inside the clip folder   (reads audio/vo.wav, sfx.json, optional audio/music.(wav|mp3)) -> audio/final_audio.wav
# numpy only. Builds a quiet upbeat bed if no music file exists, places sound effects, ducks the bed under the voice,
# then masters to the reference loudness (-14 LUFS, true peak -1 dB).
import json, os, sys, wave, subprocess, glob
import numpy as np
SR = 48000
def load(p):
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', p, '-ar', str(SR), '-ac', '1', 'audio/_t.wav'], check=True); p = 'audio/_t.wav'
    f = wave.open(p); return np.frombuffer(f.readframes(f.getnframes()), dtype=np.int16).astype(np.float32) / 32768
def save(p, x):
    w = wave.open(p, 'w'); w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((np.clip(x, -1, 1) * 32767).astype(np.int16).tobytes()); w.close()
rms = lambda x: 20 * np.log10(np.sqrt(np.mean(x * x)) + 1e-9)
t_ = lambda d: np.arange(int(d * SR)) / SR
rs = np.random.RandomState(7)
def env(d, a=0.005, r=None): t = t_(d); r = r or d; return np.minimum(1, t / a) * np.exp(-t / (r / 4))
def tone(f, d, a=0.004, harm=(1, 0.3, 0.1)): t = t_(d); return sum(h * np.sin(2 * np.pi * f * (i + 1) * t) for i, h in enumerate(harm)) * env(d, a)
def noise(d): return rs.randn(int(d * SR))
def smooth(x, n): return np.convolve(x, np.ones(n) / n, 'same')
SFX = {
    'whoosh': lambda: smooth(noise(0.34), 60) * np.sin(np.pi * t_(0.34) / 0.34) ** 2 * 5.0,                       # big camera moves, entrances
    'pop': lambda: np.sin(2 * np.pi * (520 * t_(0.09) + 2600 * t_(0.09) ** 2)) * env(0.09, 0.002),                # things appearing, face snaps
    'sparkle': lambda: sum(np.pad(tone(f, 0.5, 0.002, (1, 0.2)), (int(i * 0.045 * SR), int((4 - i) * 0.045 * SR))) for i, f in enumerate([1568, 1976, 2349, 3136, 3951])) * 0.5,  # the rule firing
    'ding': lambda: tone(1760, 0.7, 0.002, (1, 0.4, 0.15)) * 0.7,                                                  # idea bulb
    'boing': lambda: np.sin(2 * np.pi * np.cumsum(180 + 240 * np.abs(np.sin(2 * np.pi * 7 * t_(0.38)))) / SR) * env(0.38, 0.004),
    'thud': lambda: np.sin(2 * np.pi * np.cumsum(120 * np.exp(-t_(0.25) * 14) + 45) / SR) * env(0.25, 0.002) * 1.4,
    'sad': lambda: np.concatenate([tone(392, 0.28, 0.01, (1, 0.5)), tone(311, 0.5, 0.01, (1, 0.5))]) * 0.6,
    'rise': lambda: np.sin(2 * np.pi * np.cumsum(300 + 900 * (t_(0.5) / 0.5) ** 2) / SR) * np.sin(np.pi * t_(0.5) / 0.5) * 0.6,   # floating up, growing
    'fall': lambda: np.sin(2 * np.pi * np.cumsum(1100 - 800 * (t_(0.5) / 0.5)) / SR) * np.sin(np.pi * t_(0.5) / 0.5) * 0.6,
    'tick': lambda: tone(2400, 0.04, 0.001, (1,)) * 0.5,
    'sub_boom': lambda: (np.sin(2 * np.pi * np.cumsum(92 * np.exp(-t_(0.85) * 4.2) + 34) / SR) * env(0.85, 0.008, 0.85) * 1.45
                         + np.pad(smooth(noise(0.18), 35) * env(0.18, 0.004) * 0.35, (0, len(t_(0.85)) - len(t_(0.18))))),
    'door_slam': lambda: (np.sin(2 * np.pi * np.cumsum(145 * np.exp(-t_(0.42) * 11) + 42) / SR) * env(0.42, 0.002, 0.42) * 1.6
                          + np.pad(smooth(noise(0.24), 14) * env(0.24, 0.002, 0.24) * 1.1, (0, len(t_(0.42)) - len(t_(0.24))))
                          + np.pad(tone(1880, 0.14, 0.002, (1, 0.4)) * 0.22, (0, len(t_(0.42)) - len(t_(0.14))))),
    'door_open': lambda: (smooth(noise(0.55), 55) * np.sin(np.pi * t_(0.55) / 0.55) ** 1.5 * 3.0
                          + np.pad(tone(260, 0.32, 0.04, (1, 0.2)) * 0.18, (0, len(t_(0.55)) - len(t_(0.32))))),
    'hit_soft': lambda: (np.pad(smooth(noise(0.10), 12) * env(0.10, 0.002) * 0.9, (0, len(t_(0.14)) - len(t_(0.10))))
                         + np.sin(2 * np.pi * np.cumsum(160 * np.exp(-t_(0.14) * 18) + 60) / SR) * env(0.14, 0.002) * 0.7),
}
def bed(d):  # 112 bpm, C major I-V-vi-IV, marimba plucks + soft bass + shaker. Deliberately simple and quiet.
    out = np.zeros(int(d * SR) + SR); beat = 60 / 112; chords = [[261.6, 329.6, 392.0], [196.0, 246.9, 293.7], [220.0, 261.6, 329.6], [174.6, 220.0, 261.6]]
    def put(x, t, g=1.0):
        i = int(t * SR)
        if i < len(out): n = min(len(x), len(out) - i); out[i:i + n] += x[:n] * g
    b = 0
    while b * beat < d:
        ch = chords[(b // 4) % 4]; step = b % 4
        put(tone(ch[0] / 2, 0.4, 0.004, (1, 0.5, 0.2)), b * beat, 0.5)
        put(tone(ch[[0, 2, 1, 2][step]] * 2, 0.3, 0.002, (1, 0.25)), b * beat, 0.35); put(tone(ch[[1, 0, 2, 1][step]] * 2, 0.25, 0.002, (1, 0.25)), (b + 0.5) * beat, 0.28)
        for k in (0, 0.5): put(smooth(noise(0.05), 3) * env(0.05, 0.002), (b + k) * beat, 0.05)
        b += 1
    return out[:int(d * SR)]
def dark_winter_bed(d, seed=77):
    """Original copyright-free dark winter minor ambient drone + sparse soft felt-piano notes (D minor)."""
    L = max(1, int(d * SR))
    tt = np.arange(L, dtype=np.float32) / SR
    r = np.random.RandomState(seed)

    # 1. Slow breathing icy ambient drone (D2 + A2 + D3, subtle minor/sus shimmer)
    drone = np.zeros(L, dtype=np.float32)
    voices = [
        (73.42,  0.42, 0.06, 0.0),   # D2 root
        (73.68,  0.22, 0.08, 1.4),   # slight detune for depth
        (110.00, 0.24, 0.07, 2.3),   # A2 fifth
        (146.83, 0.14, 0.09, 0.7),   # D3 octave
        (174.61, 0.07, 0.05, 3.1),   # F3 minor third
    ]
    for freq, amp, lfo_hz, phase in voices:
        lfo = 0.72 + 0.28 * np.sin(2.0 * np.pi * lfo_hz * tt + phase)
        drone += (amp * lfo * np.sin(2.0 * np.pi * freq * tt + phase)).astype(np.float32)
    # Faint cold air shimmer underneath
    air = np.convolve(r.randn(L).astype(np.float32), np.ones(110, dtype=np.float32) / 110.0, "same")
    air_lfo = 0.55 + 0.45 * np.sin(2.0 * np.pi * 0.045 * tt + 0.8)
    drone += air * air_lfo * 0.18

    # 2. Sparse melancholic felt-piano / cold bell motifs in D natural/harmonic minor
    piano_raw = np.zeros(L, dtype=np.float32)
    # Frequencies (Hz): D4, E4, F4, G4, A4, Bb4, C#5, D5, F5, A3
    scale = [293.66, 329.63, 349.23, 392.00, 440.00, 466.16, 554.37, 587.33, 698.46, 220.00]
    motifs = [
        [(0.0, 293.66, 0.65), (1.3, 440.00, 0.50), (2.7, 349.23, 0.45)],
        [(0.0, 220.00, 0.55), (1.6, 349.23, 0.45), (3.1, 329.63, 0.42)],
        [(0.0, 466.16, 0.42), (1.5, 440.00, 0.48), (3.2, 293.66, 0.58)],
        [(0.0, 587.33, 0.34), (1.8, 554.37, 0.32), (3.4, 440.00, 0.46)],
        [(0.0, 392.00, 0.44), (1.7, 349.23, 0.46), (3.3, 293.66, 0.55)],
    ]
    def _note(freq, dur=3.8):
        nl = int(dur * SR)
        nt = np.arange(nl, dtype=np.float32) / SR
        env_n = np.minimum(1.0, nt / 0.025) * np.exp(-nt / 1.15)
        sig = (
            np.sin(2.0 * np.pi * freq * nt)
            + 0.26 * np.sin(2.0 * np.pi * freq * 2.0 * nt) * np.exp(-nt / 0.75)
            + 0.07 * np.sin(2.0 * np.pi * freq * 3.0 * nt) * np.exp(-nt / 0.42)
        )
        return (sig * env_n).astype(np.float32)

    cur_t = 0.8
    mi = 0
    while cur_t < d - 1.0:
        motif = motifs[mi % len(motifs)]
        for off, freq, amp in motif:
            t_on = cur_t + off + float(r.uniform(-0.08, 0.12))
            i0 = int(max(0.0, t_on) * SR)
            if i0 >= L:
                continue
            x = _note(freq, dur=3.8) * amp
            m = min(len(x), L - i0)
            piano_raw[i0:i0 + m] += x[:m]
        # Occasional lone high crystalline note
        if mi % 2 == 1 and cur_t + 5.2 < d - 1.0:
            i0 = int((cur_t + 5.2) * SR)
            x = _note(scale[int(r.randint(5, 9))], dur=4.2) * 0.22
            m = min(len(x), L - i0)
            piano_raw[i0:i0 + m] += x[:m]
        cur_t += float(r.uniform(7.2, 9.8))
        mi += 1

    # Gentle cavernous echo tail on piano notes
    piano = piano_raw.copy()
    for dly_s, gain in ((0.38, 0.28), (0.76, 0.15), (1.22, 0.07)):
        ds = int(dly_s * SR)
        if ds < L:
            piano[ds:] += piano_raw[:-ds] * gain

    out = drone * 0.72 + piano * 0.55
    # Gentle low-pass polish so it sits smoothly under narration
    out = np.convolve(out, np.ones(5, dtype=np.float32) / 5.0, "same")
    return out.astype(np.float32)


def winter_wind(d, seed=19):
    """Gentle rolling filtered winter breeze (no harsh hiss)."""
    L = max(1, int(d * SR))
    r = np.random.RandomState(seed)
    n_raw = r.randn(L).astype(np.float32)
    # Two-stage low-pass + slow swell modulation -> soft natural winter wind
    w1 = np.convolve(n_raw, np.ones(45, dtype=np.float32) / 45.0, "same")
    w2 = np.convolve(w1, np.ones(95, dtype=np.float32) / 95.0, "same")
    tt = np.arange(L, dtype=np.float32) / SR
    swell = 0.55 + 0.30 * np.sin(2 * np.pi * 0.13 * tt) + 0.15 * np.sin(2 * np.pi * 0.29 * tt + 1.2)
    return w2 * swell


vo = load('audio/vo.wav'); n = int(float(sys.argv[1]) * SR) if len(sys.argv) > 1 else len(vo) + int(0.35 * SR); pad = lambda x: np.pad(x, (0, max(0, n - len(x))))[:n]; vo = pad(vo)
# Music: play Bg_music.* ONCE at start, then crossfade (2.0s equal-power) into original dark winter minor bed!
music_cands = sorted(glob.glob('audio/Bg_music.*')) + sorted(glob.glob('audio/bg_music.*')) + sorted(glob.glob('audio/music.*'))
mfile = music_cands[0] if music_cands else None
xfade_start_sec = None
if mfile:
    m_raw = load(mfile).astype(np.float32)
    fi = min(int(0.12 * SR), len(m_raw) // 8)
    m_raw[:fi] *= np.linspace(0.0, 1.0, fi, dtype=np.float32)
    if len(m_raw) >= n:
        music = m_raw[:n].copy()
        music_label = mfile
    else:
        xf = min(int(2.0 * SR), len(m_raw) // 4)
        xf_start = len(m_raw) - xf
        xfade_start_sec = round(xf_start / SR, 2)
        dark_len = n - xf_start
        dark = dark_winter_bed(dark_len / SR)
        dark = pad(dark)[:dark_len]
        # Match RMS energy of generated dark winter bed to Bg_music so the 2s crossfade is seamless!
        ref_rms_db = rms(m_raw[np.abs(m_raw) > 1e-4])
        dark_rms_db = rms(dark[np.abs(dark) > 1e-5])
        dark *= 10 ** ((ref_rms_db - dark_rms_db) / 20.0)
        # Equal-power 2.0s crossfade (sin/cos)
        t_fade = np.linspace(0.0, np.pi / 2.0, xf, dtype=np.float32)
        music = np.zeros(n, dtype=np.float32)
        music[:len(m_raw)] = m_raw
        music[xf_start:xf_start + xf] *= np.cos(t_fade)
        dark[:xf] *= np.sin(t_fade)
        music[xf_start:n] += dark[:n - xf_start]
        music_label = f"{mfile} (0-{len(m_raw)/SR:.2f}s) -> dark_winter_bed (xfade {xfade_start_sec:.2f}s)"
elif os.environ.get("NO_SYNTH_BED", "") in ("1", "true", "yes"):
    music = dark_winter_bed(n / SR)
    music_label = "dark_winter_bed"
else:
    music = dark_winter_bed(n / SR)
    music_label = "dark_winter_bed"
# ---- sound effects: assets/sfx samples first (name_0..k.wav random variant, or name.wav), synth SFX as fallback
LIB = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "sfx")
ALIAS = {"thud": "hit_soft", "pop": "ui_pop", "tick": "ui_toggle", "whoosh": "whoosh"}
_lib = {}
def sample(name, t):
    name = ALIAS.get(name, name)
    if name not in _lib:
        fs = sorted(glob.glob(os.path.join(LIB, name + "_[0-9]*.wav"))) or sorted(glob.glob(os.path.join(LIB, name + ".wav")))
        _lib[name] = [load(f) for f in fs]
    v = _lib[name]
    if not v:
        return None
    return v[int(t * 1000 + 7) % len(v)]
vr = rms(vo[np.abs(vo) > 0.01])
K = 10 ** ((vr + 5) / 20) / 0.9           # a gain-1.0 effect peaks ~5 dB over the voice RMS (v2: was +11, too loud)
sfx = np.zeros(n)
for ev in (json.load(open('sfx.json')) if os.path.exists('sfx.json') else []):
    t, name, gain = ev[:3]
    x = sample(name, t)
    if x is None and name in SFX:
        x = SFX[name](); x = x / (np.abs(x).max() + 1e-9) * 0.9
    if x is None:
        continue
    if len(ev) > 3 and ev[3]:                     # optional length (s): trim with a 0.25 s fade
        L = int(ev[3] * SR)
        if L < len(x):
            x = x[:L].copy(); f = min(L // 2, int(0.25 * SR)); x[-f:] *= np.linspace(1, 0, f)
    i = int(max(0, t) * SR); m = min(len(x), n - i)
    if m > 0:
        sfx[i:i + m] += x[:m] * gain * K
# ---- ambience beds: amb.json [[t0, t1, name, db_under_voice], ...], looped, 0.25 s fades at the cuts
amb = np.zeros(n)
wind_cache = None
for t0, t1, name, db in (json.load(open('amb.json')) if os.path.exists('amb.json') else []):
    i0, i1 = int(t0 * SR), min(n, int(t1 * SR))
    if i1 <= i0:
        continue
    if name == "rain":
        r_rng = np.random.default_rng(77)
        raw_r = r_rng.standard_normal(i1 - i0)
        seg = smooth(raw_r, int(0.0012 * SR)) - smooth(raw_r, int(0.014 * SR))
        seg = seg * 10 ** ((vr - db - rms(seg)) / 20)
        f = min(int(0.25 * SR), len(seg) // 2)
        seg[:f] *= np.linspace(0, 1, f); seg[-f:] *= np.linspace(1, 0, f)
        amb[i0:i1] += seg
        continue
    if name == "winter_wind":
        if wind_cache is None:
            wind_cache = winter_wind(max(12.0, n / SR))
        seg = wind_cache[i0:i1].copy()
        seg = seg * 10 ** ((vr - db - rms(seg)) / 20)
        f = min(int(0.25 * SR), len(seg) // 2)
        seg[:f] *= np.linspace(0, 1, f); seg[-f:] *= np.linspace(1, 0, f)
        amb[i0:i1] += seg
        continue
    x = sample(name, 0)
    if x is None:
        continue
    off = int((t0 * 7.3 % (len(x) / SR)) * SR)
    seg = np.tile(x, 2 + (i1 - i0) // len(x))[off:off + i1 - i0]
    seg = seg * 10 ** ((vr - db - rms(x)) / 20)
    f = min(int(0.15 * SR), len(seg) // 2)
    seg[:f] *= np.linspace(0, 1, f); seg[-f:] *= np.linspace(1, 0, f)
    amb[i0:i1] += seg
# duck the music under the voice; level relative to the voice (MUSIC_DB under, default 21)
e = smooth(np.abs(vo), int(0.12 * SR)); duck = 1 - 0.45 * np.clip(e / (e.max() * 0.25 + 1e-9), 0, 1)
if np.abs(music).max() > 1e-6:
    music *= 10 ** ((vr - float(os.environ.get("MUSIC_DB", 21)) - rms(music)) / 20); music *= duck
# Dramatic silence dropouts before key twists ("Somebody was Leo.", "Stay warm.") & sharp prison cuts!
cues = json.load(open('mix_cues.json')) if os.path.exists('mix_cues.json') else {}
for a_s, b_s in cues.get('dropouts', []):
    i0, i1 = max(0, int(a_s * SR)), min(n, int(b_s * SR))
    if i1 > i0:
        fi = min(int(0.06 * SR), (i1 - i0) // 2)
        if fi > 0:
            music[i0:i0 + fi] *= np.linspace(1.0, 0.0, fi)
        music[i0 + fi:i1] = 0.0
        amb[i0 + fi:i1] *= 0.15
for seg_m in cues.get('music_segments', []):
    a_s, b_s = float(seg_m[0]), float(seg_m[1])
    mode = str(seg_m[2]) if len(seg_m) > 2 else 'normal'
    delay_s = float(seg_m[3]) if len(seg_m) > 3 else 0.45
    i0, i1 = max(0, int(a_s * SR)), min(n, int(b_s * SR))
    if i1 <= i0 or mode == 'normal':
        continue
    if mode == 'cut_hard':
        fi = min(int(0.012 * SR), (i1 - i0) // 2)
        if fi > 0:
            music[i0:i0 + fi] *= np.linspace(1.0, 0.0, fi)
        music[i0 + fi:i1] = 0.0
    elif mode == 'piano_delay':
        di = min(i1, i0 + int(max(0.0, delay_s) * SR))
        fi = min(int(0.015 * SR), max(0, di - i0))
        if fi > 0:
            music[i0:i0 + fi] *= np.linspace(1.0, 0.0, fi)
        music[i0 + fi:di] = 0.0
        if i1 > di:
            fo = min(int(0.25 * SR), i1 - di)
            music[di:di + fo] *= np.linspace(0.0, 1.0, fo)
for a_s, b_s in cues.get('prison_ranges', []):
    i0, i1 = max(0, int(a_s * SR)), min(n, int(b_s * SR))
    if i1 > i0:
        # Abruptly drop upbeat music down inside ny_prison/ny_abyss so icy wind & echo own the mood
        fc = min(int(0.18 * SR), (i1 - i0) // 2)
        if fc > 0:
            music[i0:i0 + fc] *= np.linspace(1.0, 0.12, fc)
        music[i0 + fc:i1] *= 0.12
for _ht, _hname, _hg in cues.get('hits', []):
    _hx = None
    if _hname == 'heartbeat':
        _L = int(0.55 * SR)
        _tt = np.arange(_L) / float(SR)
        _b1 = np.sin(2 * np.pi * 56 * _tt) * np.exp(-_tt * 22.0)
        _b2 = np.sin(2 * np.pi * 48 * np.maximum(0.0, _tt - 0.19)) * np.exp(-np.maximum(0.0, _tt - 0.19) * 24.0) * (_tt >= 0.19)
        _hx = (_b1 + 0.72 * _b2)
        _hx = _hx / (np.abs(_hx).max() + 1e-9) * 0.9
    elif _hname in SFX:
        _hx = SFX[_hname]()
    if _hx is not None:
        _hi = int(max(0.0, float(_ht)) * SR)
        _hm = min(len(_hx), n - _hi)
        if _hm > 0:
            sfx[_hi:_hi + _hm] += _hx[:_hm] * float(_hg) * K
mix = vo + music + sfx + amb
# Crisp seamless-loop micro-fade (15ms) so final Frost Door slam loops cleanly back into opening frame
fade = min(len(mix), max(1, int(0.015 * SR)))
mix[-fade:] *= np.linspace(1, 0, fade)
save('audio/mix.wav', mix * 0.8)
subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', 'audio/mix.wav', '-af', 'acompressor=threshold=-18dB:ratio=3:attack=5:release=80,loudnorm=I=-14:TP=-1:LRA=5', '-ar', '48000', '-ac', '2', 'audio/final_audio.wav'], check=True)
print(json.dumps({'seconds': round(n / SR, 2), 'voice_rms_db': round(float(vr), 1), 'bed_rms_db': round(float(rms(music)), 1), 'sfx_events': int(len(json.load(open('sfx.json')))) if os.path.exists('sfx.json') else 0, 'sfx_rms_db': round(float(rms(sfx[np.abs(sfx) > 1e-4])) if np.abs(sfx).max() > 0 else -99, 1), 'amb_rms_db': round(float(rms(amb[np.abs(amb) > 1e-5])) if np.abs(amb).max() > 0 else -99, 1), 'music': music_label}))
if os.path.exists('audio/_t.wav'): os.remove('audio/_t.wav')
