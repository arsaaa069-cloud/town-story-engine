"""Aura Kit. Claude runs this for you.
  python kit.py setup            what is installed, what is missing
  python kit.py setup all        install the helpers and the free voices (about 550 MB)
  python kit.py character NAME   makes a person from characters/NAME.json and draws them from all sides
  python kit.py voice NAME       read the words of aura/films/NAME.py out loud
  python kit.py check NAME       list mistakes
  python kit.py pictures NAME [--shots a,b]   one picture of every shot, on one page
  python kit.py sound NAME       voices, music and sounds together
  python kit.py video NAME [--small] [--part 400]   the finished video (the same command goes on where it stopped)"""
import glob, os, platform, shutil, subprocess, sys, urllib.request
HOME = os.path.dirname(os.path.abspath(__file__)); WIN = os.name == "nt"; VENV = os.path.join(HOME, ".venv"); BIN = os.path.join(VENV, "Scripts" if WIN else "bin"); VPY = os.path.join(BIN, "python.exe" if WIN else "python"); FF = os.path.join(BIN, "ffmpeg.exe" if WIN else "ffmpeg")
VOICE = os.path.join(HOME, "voice"); URL = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/"; FILES = {"kokoro-v1.0.onnx": 300_000_000, "voices-v1.0.bin": 25_000_000}
if hasattr(sys.stdout, "reconfigure"): sys.stdout.reconfigure(encoding="utf-8", errors="replace", line_buffering=True)


def stop(m): print("PROBLEM: " + m); sys.exit(1)


def get(url, path, least=0):
    last = [-1]
    def show(a, b, c):
        k = int(a * b * 10 / max(1, c))
        if k != last[0] and c > 5e6: last[0] = k; print("  %d%%" % min(100, k * 10))
    print("Downloading", os.path.basename(path)); urllib.request.urlretrieve(url, path + ".part", show)
    if os.path.getsize(path + ".part") < least: stop("the download broke off. Run the same command again.")
    os.replace(path + ".part", path)


def have():
    return dict(helpers=os.path.isfile(VPY) and os.path.isfile(FF), voice=all(os.path.isfile(os.path.join(VOICE, f)) and os.path.getsize(os.path.join(VOICE, f)) > n for f, n in FILES.items()), sounds=len(glob.glob(HOME + "/aura/sound/orchestra/*.ogg")) > 100)


def blender():
    sys.path.insert(0, HOME); import settings; b = settings.blender_exe(required=False)
    if not b: return None, (0, 0)
    try: return b, tuple(int(x) for x in subprocess.run([b, "--version"], capture_output=True, text=True, timeout=90).stdout.split()[1].split(".")[:2])
    except Exception: return b, (0, 0)


def setup(everything):
    if everything:
        if not (3, 10) <= sys.version_info[:2] <= (3, 13): stop("this needs Python 3.10 to 3.13, here is %s. Install Python 3.12 from python.org and use that one." % platform.python_version())
        if shutil.disk_usage(HOME).free < 3e9: stop("less than 3 GB of free space on this disk.")
        if not os.path.isfile(VPY): subprocess.run([sys.executable, "-m", "venv", VENV], check=True)
        if not have()["helpers"]:
            print("Installing the helpers ..."); subprocess.run([VPY, "-m", "pip", "install", "-q", "--disable-pip-version-check", "-r", os.path.join(HOME, "requirements.txt")], check=True)
            shutil.copy(subprocess.run([VPY, "-c", "import imageio_ffmpeg as f; print(f.get_ffmpeg_exe())"], capture_output=True, text=True, check=True).stdout.strip(), FF)
        os.makedirs(VOICE, exist_ok=True)
        for f, n in FILES.items():
            p = os.path.join(VOICE, f)
            if not (os.path.isfile(p) and os.path.getsize(p) > n): get(URL + f, p, n)
        if not have()["sounds"]: stop("the sound files are missing. Download the Aura Kit again and unpack all of it.")
    h = have(); b, v = blender(); print("Python   ok   " + platform.python_version())
    for k in h: print("%-8s %s" % (k.capitalize(), "ok" if h[k] else "MISSING   python kit.py setup all"))
    print("Blender  " + ("ok   %d.%d" % v if v >= (4, 2) else "TOO OLD, need 4.2 or newer" if b else "MISSING   free from https://www.blender.org/download/"))
    if all(h.values()) and v >= (4, 2): print("READY")


def run(*a, ok=False):
    r = subprocess.run([VPY, *a], cwd=HOME, env={**os.environ, "PATH": BIN + os.pathsep + os.environ.get("PATH", ""), "PYTHONIOENCODING": "utf-8", "PYTHONUNBUFFERED": "1"}).returncode
    if r and not ok: sys.exit(r)
    return r


def opt(name, d=None): return sys.argv[sys.argv.index(name) + 1] if name in sys.argv else d


def main():
    a = sys.argv[1:]
    if not a or a[0] not in ("setup", "character", "voice", "check", "pictures", "sound", "video"): print(__doc__); return
    if a[0] == "setup": return setup(a[1:] == ["all"])
    if not all(have().values()): stop("not everything is installed yet. Run: python kit.py setup")
    if a[0] == "character":
        if len(a) < 2: stop("which one? There is: " + ", ".join(sorted(os.path.basename(p)[:-5] for p in glob.glob(HOME + "/characters/*.json"))))
        run("aura/make_character.py", a[1]); os.environ["LOOK"] = a[1]; d = os.path.join(HOME, "aura", "out", "look", "frames"); [os.remove(p) for p in glob.glob(d + "/*.png")]
        run("aura/film.py", "aura/films/look.py", "--stills", "each", "--res", opt("--res", "540x720"), "--samples", opt("--samples", "16")); run("aura/grid.py", "look", "3", opt("--res", "540x720").split("x")[0], a[1]); print("Look at:", os.path.join(HOME, "aura", "out", a[1] + ".jpg")); return
    films = sorted(os.path.basename(p)[:-3] for p in glob.glob(HOME + "/aura/films/*.py")); n = a[1] if len(a) > 1 else ""
    if n not in films: stop("which film? There is: " + ", ".join(films))
    f, out = "aura/films/%s.py" % n, os.path.join(HOME, "aura", "out", n)
    if a[0] == "voice": run("aura/voices.py", n)
    elif a[0] == "check": sys.exit(run("aura/check.py", n, ok=True))
    elif a[0] == "pictures":
        run("aura/film.py", f, "--stills", "each", "--res", "432x768", "--samples", "12", *(["--shots", opt("--shots")] if "--shots" in a else [])); run("aura/grid.py", n, "4", "324"); print("Look at:", os.path.join(HOME, "aura", "out", n + ".jpg"))
    elif a[0] == "sound": run("aura/sound.py", n); print("Listen to:", os.path.join(out, "audio", "film.wav"))
    else:
        small = "--small" in a; run("aura/check.py", n); run("aura/sound.py", n); part = int(opt("--part", 240))
        while True:                                             # drawn in parts, so a stop costs little
            before = len(glob.glob(out + "/frames/*.png")); r = run("aura/film.py", f, "--res", "432x768" if small else "1080x1920", "--samples", "12" if small else "32", "--part", str(part), ok=True); now = len(glob.glob(out + "/frames/*.png"))
            if r == 1 and now == before and now: break          # nothing left to draw
            if r: stop("drawing stopped, usually too little memory. Close the browser and games and run the same command: finished pictures are kept.")
            print("%d pictures are ready" % now)
            if "--part" in a: import json; d = len(json.load(open(out + "/bake.json"))["frames"]); sys.exit(0) if now < d else None
        run("aura/finish.py", "finish", n); print("Your video:", os.path.join(out, "film.mp4"))


if __name__ == "__main__": main()
