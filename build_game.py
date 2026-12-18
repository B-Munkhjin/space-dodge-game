import subprocess
import sys
import urllib.request
from pathlib import Path


ROOT = Path(__file__).resolve().parent
WEB_DIR = ROOT / "game" / "build" / "web"
BROWSERFS_URL = (
    "https://raw.githubusercontent.com/pygame-web/pygbag/"
    "96357e7e4e39edc9d6be2b83195162e525f86419/static/browserfs.min.js"
)

subprocess.run(
    [sys.executable, "-m", "pygbag", "--build", "--title", "Солирын бороо", "game"],
    cwd=ROOT,
    check=True,
)

with urllib.request.urlopen(BROWSERFS_URL, timeout=30) as response:
    (WEB_DIR / "browserfs.min.js").write_bytes(response.read())

index_file = WEB_DIR / "index.html"
html = index_file.read_text(encoding="utf-8")
runtime_tag = '<script src="https://pygame-web.github.io/cdn/'
if runtime_tag not in html:
    raise SystemExit("Pygbag runtime script tag was not found in the generated index.html")
html = html.replace(runtime_tag, '<script src="browserfs.min.js"></script>\n' + runtime_tag, 1)
index_file.write_text(html, encoding="utf-8")