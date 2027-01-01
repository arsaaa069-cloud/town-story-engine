"""Free voices (Kokoro, on this computer): one for every person.  python aura/voices.py <film>
A film may choose others:  VOICE = {"narrator": "af_heart", "nox": ("am_puck", 1.0)}   (name, speed)"""
import importlib, json, os, sys
import numpy as np, soundfile
H = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [H, H + "/films"]
WHO = dict(narrator=("am_michael", 1.08), king=("am_onyx", .92), nox=("am_fenrir", .92), drip=("af_nicole", .95), kiko=("af_bella", 1.0), bram=("am_eric", .95), rook=("bm_fable", .95), tomas=("bm_george", .9))


def of(who):
    """The voice of a person: from the character card, or the fixed ones above."""
    p = "%s/people/%s/card.json" % (H, who)
    if not os.path.exists(p): return WHO.get(who, WHO["narrator"])
    v = json.load(open(p, encoding="utf8"))["voice"]; return v["free"], v["speed"]


def main(film):
    import sound
    from kokoro_onnx import Kokoro
    m = importlib.import_module(film); d = "%s/out/%s" % (H, film); os.makedirs(d + "/audio", exist_ok=True); mine = getattr(m, "VOICE", {}); jp, lp = d + "/audio/made.json", d + "/lengths.json"; made = json.load(open(jp)) if os.path.exists(jp) else {}; L = {}; k = None
    own = {n: p for n in range(len(m.LINES)) for p in ["%s/films/%s_voice/%d.mp3" % (H, film, n + 1)] if os.path.exists(p)}          # recorded voices: 1.mp3, 2.mp3 ... in the folder films/<film>_voice
    for i, (who, text, *say) in enumerate(m.LINES):
        v = mine.get(who) or of(who); v, sp = v if isinstance(v, (tuple, list)) else (v, 1.0); words = (say[0] if say else text).replace("|", " "); key = "%s %s %s" % (v, sp, words) if i not in own else "own %d" % os.path.getsize(own[i]); p = d + "/audio/l%d.wav" % i
        if i in own and (made.get(str(i)) != key or not os.path.exists(p)):
            import subprocess; subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", own[i], p], check=True); made[str(i)] = key
        if made.get(str(i)) != key or not os.path.exists(p):
            k = k or Kokoro(os.path.join(H, "..", "voice", "kokoro-v1.0.onnx"), os.path.join(H, "..", "voice", "voices-v1.0.bin")); x, sr = k.create(words, voice=v, speed=sp, lang="en-gb" if v[0] == "b" else "en-us"); soundfile.write(p, np.asarray(x, np.float32), sr); made[str(i)] = key
        sec = sound.voice(dict(who=who), p)[1]; L["%s|%s" % (who, text)] = round(sec, 3); print("%-9s %4.1f s  %s" % (who, sec, text))
    json.dump(made, open(jp, "w")); json.dump(L, open(lp, "w", encoding="utf8"), ensure_ascii=False); print("%d lines, %.1f seconds of talking" % (len(L), sum(L.values())))


if __name__ == "__main__": main(sys.argv[1])
