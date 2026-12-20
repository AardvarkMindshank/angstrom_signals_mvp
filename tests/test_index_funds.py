"""The Snapshot's index cards open funds the worker always prices (20 Dec 2026: DIA added for the Dow card)."""
import re
from pathlib import Path

import run_alerts


def test_snapshot_index_cards_open_always_priced_funds():
    src = (Path(__file__).resolve().parent.parent / "web/src/pages/snapshot/Snapshot.jsx").read_text()
    block = re.search(r"spx: \"Stock\|SPY\".*?\}", src, re.S).group(0)
    opens = set(re.findall(r'"Stock\|([A-Z]+)"', block))
    assert opens == {"SPY", "QQQ", "DIA"}
    assert opens <= set(run_alerts.INDEX_FUNDS)
