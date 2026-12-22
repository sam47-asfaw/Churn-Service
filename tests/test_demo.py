import importlib.util
import json
import random
import shutil
import subprocess
from pathlib import Path

import pytest

from churn_service.features import CHOICES
from churn_service.model import load, score

ROOT = Path(__file__).parents[1]


def test_standalone_page_is_up_to_date():
    spec = importlib.util.spec_from_file_location("build_demo", ROOT / "scripts" / "build_demo.py")
    build_demo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(build_demo)
    page = build_demo.build()
    assert "/static/" not in page
    assert build_demo.OUT.read_text(encoding="utf-8") == page, "run python scripts/build_demo.py"


@pytest.mark.skipif(not shutil.which("node"), reason="needs Node.js")
def test_browser_and_python_scores_agree():
    rng = random.Random(1)
    customers = [{
        "tenure_in_months": rng.randint(1, 72),
        "number_of_referrals": rng.randint(0, 11),
        "number_of_dependents": rng.randint(0, 5),
        **{name: rng.choice(options) for name, (_, options) in CHOICES.items()},
    } for _ in range(500)]
    script = """
      const { scoreCustomer } = require(process.argv[1]);
      const { model, customers } = JSON.parse(require("fs").readFileSync(0));
      console.log(JSON.stringify(customers.map(c => scoreCustomer(model, c))));
    """
    model = load()
    run = subprocess.run(["node", "-e", script, str(ROOT / "churn_service/static/score.js")],
                         input=json.dumps({"model": model, "customers": customers}),
                         capture_output=True, text=True, check=True)
    for ours, theirs in zip((score(model, c) for c in customers), json.loads(run.stdout), strict=True):
        assert theirs["churn_probability"] == pytest.approx(ours["churn_probability"], abs=2e-4)
        assert theirs["status"] == ours["status"]
        assert {f["feature"]: f["value"] for f in theirs["factors"]} == \
               {f["feature"]: f["value"] for f in ours["factors"]}
