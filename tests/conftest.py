import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT / "app" / "agent", ROOT / "evals", ROOT / "gateway" / "lambda_tools", ROOT / "app" / "agent" / "tools"):
    sys.path.insert(0, str(p))
