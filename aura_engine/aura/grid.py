"""Pictures of a film in rows, with their names: python aura/grid.py <film> [columns] [width]"""
import glob, os, sys
from PIL import Image, ImageDraw
H = os.path.dirname(os.path.abspath(__file__)); f = sorted(glob.glob(H + "/out/%s/frames/*.png" % sys.argv[1])); c = int(sys.argv[2]) if len(sys.argv) > 2 else 5; w = int(sys.argv[3]) if len(sys.argv) > 3 else 390; _q = Image.open(f[0]); h = w * _q.height // _q.width; name = sys.argv[4] if len(sys.argv) > 4 else sys.argv[1]
s = Image.new("RGB", (w * c, h * -(-len(f) // c)))
for i, p in enumerate(f): s.paste(Image.open(p).convert("RGB").resize((w, h), Image.LANCZOS), (i % c * w, i // c * h)); ImageDraw.Draw(s).text((i % c * w + 6, i // c * h + 6), os.path.basename(p)[:-4], fill=(255, 255, 0))
s.save(H + "/out/%s.jpg" % name, quality=92); print(s.size)
