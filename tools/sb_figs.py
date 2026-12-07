"""Make the inkscape-scalebar page figures by running the extension itself
(through inkex) on the repo's own test images, then swapping each linked
TIFF for an embedded PNG so a browser can show it.

Run: PYTHONPATH=/usr/share/inkscape/extensions REPO=<checkout> python3 sb_figs.py OUT
The SVGs in img/ had their embedded pictures compressed further by hand, so
a fresh run gives larger files that look the same."""
import tempfile, base64, io, os, re, sys
REPO = os.environ.get("REPO") or os.path.expanduser("~/src/inkscape-scalebar")  # a checkout of the code branch
sys.path.insert(0, REPO)
import numpy as np
from PIL import Image
import inkex
from scalebar import ScaleBar
from panels import FigurePanels

W = tempfile.mkdtemp()
OUT = sys.argv[1]
os.makedirs(OUT, exist_ok=True)
D = REPO + "/tests/data/"


def png_uri(path, maxw=None):
    im = Image.open(path)
    if im.mode in ("P", "RGB", "RGBA"):
        im = im.convert("RGB")
    else:
        a = np.asarray(im).astype(float)
        lo, hi = np.percentile(a, [0.3, 99.7])
        im = Image.fromarray(np.clip((a - lo) / (hi - lo) * 255, 0, 255).astype(np.uint8))
    if maxw and im.size[0] > maxw:
        im = im.resize((maxw, round(im.size[1] * maxw / im.size[0])), Image.Resampling.LANCZOS)
    b = io.BytesIO()
    if im.mode == "RGB" and path.endswith("rgb-crop.tif"):
        im.save(b, "JPEG", quality=88); mime = "image/jpeg"
    else:
        im.save(b, "PNG", optimize=True); mime = "image/png"
    return f"data:{mime};base64," + base64.b64encode(b.getvalue()).decode()


def run(ext, svg, args, name, maxw=None):
    p = os.path.join(W, name + ".in.svg")
    open(p, "w").write(svg)
    os.environ["DOCUMENT_PATH"] = p
    out = io.BytesIO()
    ext().run([*args, p], output=out)
    text = out.getvalue().decode()
    def swap(m):
        return f'xlink:href="{png_uri(m.group(1), maxw)}"'
    text = re.sub(r'xlink:href="(/[^"]+\.tif)"', swap, text)
    open(os.path.join(OUT, name + ".svg"), "w").write(text)
    print(name, len(text))


HEAD = '<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="{w}mm" height="{h}mm" viewBox="0 0 {w} {h}">{body}</svg>'

# 1. the xylem strip, one bar
strip = D + "nikon-nis-20x-rgb-crop.tif"
body = f'<image id="xylem" x="0" y="0" width="250" height="12" preserveAspectRatio="none" xlink:href="{strip}"/>'
run(ScaleBar, HEAD.format(w=250, h=12, body=body), ["--position=bottom-right", "--font_size=1.3", "--thickness=0.45", "--margin=1"], "xylem", maxw=2000)

# 2. three panels, one common bar length; the SEM cropped above its data bar
# the Zeiss SEM files come zipped in tests/data; unpack them, and keep a
# plain PNG of the 1k one (no metadata) for the drawn-line figure
import zipfile
zipfile.ZipFile(D + "zeiss-sem.zip").extractall(W + "/zeiss")
z = W + "/zeiss/test_tiff_Zeiss_SEM_1k.tif"
Image.open(z).convert("L").save(W + "/zeiss1k.png")
body = (
    f'<defs><clipPath id="crop"><rect x="140" y="0" width="60" height="40"/></clipPath></defs>'
    f'<image id="p0" x="0" y="0" width="60" height="60" xlink:href="{D}leica-tcs.tif"/>'
    f'<image id="p1" x="70" y="0" width="60" height="60" xlink:href="{D}fluoview-fv500-page0.tif"/>'
    f'<image id="p2" x="140" y="0" width="60" height="45" clip-path="url(#crop)" xlink:href="{z}"/>'
)
run(FigurePanels, HEAD.format(w=180, h=60, body=body), ["--width=180", "--columns=3"], "panels", maxw=1024)

# 3. the Zeiss SEM with its own burnt-in bar, ours alongside
body = f'<image id="sem" x="0" y="0" width="160" height="120" xlink:href="{z}"/>'
run(ScaleBar, HEAD.format(w=160, h=120, body=body), ["--position=top-right", "--box=dark"], "zeiss", maxw=1024)

# 4. the same image calibrated by a line drawn along its burnt-in 200 um bar
k = 160 / 1024
line = f'<path id="ruler" d="M {21.5*k:.4f},{733.5*k:.4f} H {97.5*k:.4f}" style="stroke:#ff0000;stroke-width:0.3"/>'
body = f'<image id="sem" x="0" y="0" width="160" height="120" xlink:href="data:image/png;base64,{base64.b64encode(open(W + "/zeiss1k.png","rb").read()).decode()}"/>' + line
run(ScaleBar, HEAD.format(w=160, h=120, body=body), ["--source=line", "--line_length=200 µm", "--position=top-right", "--box=dark", "--id=sem", "--id=ruler"], "zeiss-line")
