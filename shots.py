"""Screenshot every section with animations frozen at 9s (headless Chrome).

    python shots.py [assets_dir] [out_dir]
"""
import glob
import os
import re
import shutil
import subprocess
import sys
import tempfile

ASSETS = sys.argv[1] if len(sys.argv) > 1 else "assets"
OUT = sys.argv[2] if len(sys.argv) > 2 else "screenshots"
CHROME = next((p for p in [os.environ.get("CHROME", ""), shutil.which("google-chrome") or "", shutil.which("chromium") or "",
                           "C:/Program Files/Google/Chrome/Application/chrome.exe",
                           "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe"] if p and os.path.exists(p)), None)

os.makedirs(OUT, exist_ok=True)
tmp = tempfile.mkdtemp()
for svg in sorted(glob.glob(os.path.join(ASSETS, "*.svg"))):
    src = open(svg, encoding="utf-8").read()
    w, h = (int(float(v)) for v in re.search(r'width="([\d.]+)" height="([\d.]+)"', src).groups())
    html = f"""<!DOCTYPE html><html><body style="margin:0;background:#0d1117">{src}
<script>
document.getAnimations().forEach(a => {{ a.pause(); a.currentTime = {int(os.environ.get("SHOT_MS", "9000"))}; }});
</script></body></html>"""
    page = os.path.join(tmp, os.path.basename(svg) + ".html")
    open(page, "w", encoding="utf-8").write(html)
    png = os.path.abspath(os.path.join(OUT, os.path.basename(svg).replace(".svg", ".png")))
    subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--hide-scrollbars", f"--window-size={w},{h}",
                    "--virtual-time-budget=3000", f"--screenshot={png}", "file:///" + page.replace("\\", "/")],
                   capture_output=True, timeout=120)
    print(png, os.path.exists(png))
