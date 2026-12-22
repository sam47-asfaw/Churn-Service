"""Pack the demo page, its code and the model into one file that needs no server.

    python scripts/build_demo.py
"""

import json
import re
from pathlib import Path

ROOT = Path(__file__).parents[1]
STATIC = ROOT / "churn_service" / "static"
OUT = ROOT / "docs" / "index.html"


def build():
    def read(name):
        return (STATIC / name).read_text(encoding="utf-8")

    model = json.loads((ROOT / "churn_service" / "model.json").read_text(encoding="utf-8"))
    embedded = json.dumps(model, ensure_ascii=False).replace("<", "\\u003c")
    page = read("index.html").replace(
        '<link rel="stylesheet" href="/static/style.css">', f"<style>\n{read('style.css')}</style>")
    page = page.replace('<script src="/static/score.js">',
                        f'<script>window.CHURN_MODEL = {embedded};</script>\n<script src="/static/score.js">')
    return re.sub(r'<script src="/static/(\w+\.js)"></script>',
                  lambda m: f"<script>\n{read(m[1])}</script>", page)


if __name__ == "__main__":
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(build(), encoding="utf-8")
    print(f"Wrote {OUT.relative_to(ROOT)}")
