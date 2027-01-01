"""The pricing page promises what the app allows (1 Jan 2027: it promised 15 and 50 Radar scans, hourly; the app runs 5, four-hourly)."""
import re
from pathlib import Path

import plans
import prism_scans

PAGE = (Path(__file__).parent.parent / "website" / "pricing.html").read_text()


def _row(name):
    row = re.search(r"<tr><th scope=\"row\">(?:<b[^>]*>)?" + name + r".*?</tr>", PAGE).group(0)
    return [re.sub(r"<[^>]+>", "", c) for c in re.findall(r"<td>(.*?)</td>", row)]


def test_radar_scans_on_the_page_are_the_plans_and_no_more_than_the_app_runs():
    said = [int(re.match(r"\d+", c).group(0)) for c in _row("Radar")]
    assert said == [plans.LIMITS[p]["scans"] for p in ("free", "plus", "pro", "elite")]
    assert max(said) <= prism_scans.MAX_ACTIVE_SCANS
    assert "1H" not in prism_scans.TIMEFRAMES and "hourly" not in PAGE


def test_funnels_on_the_page_are_the_plans():
    assert [int(re.match(r"\d+", c).group(0)) for c in _row("Funnels")[1:]] == [plans.LIMITS[p]["funnels"] for p in ("plus", "pro", "elite")]
    assert f"{plans.LIMITS['pro']['funnels']} funnels on any pool" in PAGE and f"{plans.LIMITS['elite']['funnels']} funnels" in PAGE
