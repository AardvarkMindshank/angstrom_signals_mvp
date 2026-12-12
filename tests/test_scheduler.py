"""⏰ The scheduled-jobs clock (scheduler.py): cron reading, what is due, and when it holds back."""
from datetime import datetime, timedelta, timezone

import scheduler as s

UTC = timezone.utc


def at(text):
    return datetime.fromisoformat(text).replace(tzinfo=UTC)


def test_cron_fields():
    assert s.last_due("23 */4 * * *", at("2026-12-12 09:10")) == at("2026-12-12 08:23")
    assert s.last_due("4,19,34,49 * * * *", at("2026-12-12 09:33")) == at("2026-12-12 09:19")
    assert s.last_due("41 22 * * 1-5", at("2026-12-13 10:00")) == at("2026-12-11 22:41")     # Sunday: Friday's
    assert s.last_due("37 4 18 * *", at("2026-12-20 00:00")) == at("2026-12-18 04:37")
    assert s.last_due("7 13 * * 2,5", at("2026-12-12 09:00")) == at("2026-12-11 13:07")      # Saturday: Friday's
    assert s.last_due("*/5 * * * *", at("2026-12-12 09:04")) == at("2026-12-12 09:00")
    assert s.last_due("0 0 * * 0", at("2026-12-13 00:00")) == at("2026-12-13 00:00")          # Sunday as 0
    assert s.last_due("0 0 * * 7", at("2026-12-13 00:00")) == at("2026-12-13 00:00")          # and as 7


def run(created, status="completed"):
    return {"created_at": created.strftime("%Y-%m-%dT%H:%M:%SZ"), "status": status}


def test_starts_only_when_the_due_time_has_no_run():
    now = at("2026-12-12 09:10")
    crons = ["23 */4 * * *"]                                                  # due 08:23
    assert s.decide(crons, [run(at("2026-12-12 04:30"))], now)[0] is True     # the 08:23 time was skipped
    assert s.decide(crons, [run(at("2026-12-12 08:25"))], now)[0] is False    # GitHub ran it
    assert s.decide(crons, [run(at("2026-12-12 08:22"))], now)[0] is False    # a little early still counts
    assert s.decide(crons, [run(at("2026-12-12 04:30"), "in_progress")], now)[0] is False
    assert s.decide(crons, [], now)[0] is True


def test_old_misses_are_not_caught_up_and_once_only():
    now = at("2026-12-20 00:00")
    assert s.decide(["37 4 18 * *"], [run(at("2026-11-18 05:00"))], now)[0] is False      # 18th: 43 hours ago
    now = at("2026-12-18 06:00")
    assert s.decide(["37 4 18 * *"], [run(at("2026-11-18 05:00"))], now)[0] is True
    # one catch-up: after it starts, its run counts for the same due time
    assert s.decide(["37 4 18 * *"], [run(now)], now + timedelta(minutes=5))[0] is False


def test_reads_the_schedules_from_the_workflow_files():
    found = s.schedules()
    assert "george.yml" in found and found["george.yml"] == ["23 */4 * * *"]
    assert "funnel.yml" in found and "set-studies.yml" in found
    for crons in found.values():
        for c in crons:
            s.parse_cron(c)                                                    # every schedule is readable


def test_no_token_starts_nothing(monkeypatch, capsys):
    monkeypatch.delenv("GITHUB_DISPATCH_TOKEN", raising=False)
    assert s.main() == 1
    assert "not set" in capsys.readouterr().out


def test_waits_for_githubs_own_late_run_first():
    crons = ["9 * * * *"]
    assert s.decide(crons, [run(at("2026-12-12 08:12"))], at("2026-12-12 09:20"))[0] is False   # 09:09 + 15 not yet
    assert s.decide(crons, [run(at("2026-12-12 08:12"))], at("2026-12-12 09:25"))[0] is True


def test_a_broken_workflow_file_is_skipped(tmp_path):
    (tmp_path / "list.yml").write_text("- just\n- a list\n")
    (tmp_path / "bad.yml").write_text("on: [unclosed\n")
    (tmp_path / "ok.yml").write_text("on:\n  schedule:\n    - cron: '5 * * * *'\n  workflow_dispatch:\njobs: {}\n")
    assert s.schedules(tmp_path) == {"ok.yml": ["5 * * * *"]}
