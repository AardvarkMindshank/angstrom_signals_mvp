"""Signal Groups and Signal Sets (design: docs/design/groups_sets.md).

Validator, evaluator and starter templates. Evaluation is on demand (live mode only) through the Signal Library
engine; nothing runs in the background. Storage and sharing live in sql/2026-11-04_signal_groups.sql.
"""

import json
from pathlib import Path

from .evaluate import evaluate_group  # noqa: F401
from .sets import content_sha256, evaluate_set, scannable  # noqa: F401
from .validate import validate_group, validate_set, validate_stored_group, validate_stored_set  # noqa: F401
from .settings import SettleError, settle_both, settle_group, settle_set  # noqa: F401

STARTERS_DIR = Path(__file__).resolve().parent / "starters"
STARTERS = {
    "starter:trend-confirmation": "trend_confirmation.json",
    "starter:reversal-evidence": "reversal_evidence.json",
    # The dashboard's three readings as Groups (docs/design/library_completion.md)
    "starter:trend": "trend.json",
    "starter:stretch": "stretch.json",
    "starter:flow": "flow.json",
}
# 18 Dec 2026 (trader review, Angus agreed): the two Nov 2026 starters had no label rules (always "Neutral") and their
# useful parts are in the 24 provided Groups or belong in Sets. Kept as engine test fixtures, no longer provided.
RETIRED_STARTERS = ("starter:trend-confirmation", "starter:reversal-evidence")
PROVIDED_STARTERS = tuple(a for a in STARTERS if a not in RETIRED_STARTERS)


def starter(alias: str) -> dict:
    return json.loads((STARTERS_DIR / STARTERS[alias]).read_text(encoding="utf-8"))
