"""25 Dec 2026 (Angus): the data map can't fall behind the code. A new outside address, a second path to the same data or
a new timed job fails here until it is on ops/data_map.json, with what it is for, how often and what checks it."""
import copy

import data_map as dm


def test_the_map_says_everything_the_code_uses():
    problems = dm.missing()
    assert not problems, "Update ops/data_map.json, then run python data_map.py:\n" + "\n".join(problems)


def test_the_page_is_made_from_the_map():
    assert dm.PAGE.read_text() == dm.page(), "Run python data_map.py"


def test_every_feed_says_how_often_why_who_reads_it_and_what_checks_it():
    for f in dm.load()["feeds"]:
        for key in ("what", "order", "store", "refresh", "why", "readers", "check"):
            assert f[key], f"{f['id']} has no {key}"


def test_a_new_path_or_job_is_caught():
    doc = copy.deepcopy(dm.load())
    doc["feeds"] = [f for f in doc["feeds"] if f["id"] != "derivatives"]
    doc["jobs"] = [j for j in doc["jobs"] if j["file"] != "cf-drivers.yml"]
    next(f for f in doc["feeds"] if f["id"] == "macro-drivers")["files"] = []
    said = "\n".join(dm.missing(doc))
    assert "api.coinalyze.net" in said and "cf-drivers.yml runs on a timer" in said and "cf_drivers.py reads api.eia.gov" in said
