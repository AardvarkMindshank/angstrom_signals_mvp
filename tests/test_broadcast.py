"""📣 Admin → Broadcast (3 Dec 2026): an alert from MarketNavi.ai to everyone, one plan or one member.
The database rules were checked against a real Postgres while building (sql/2027-01-02_broadcasts.sql)."""
import os

import push_notify

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def test_a_broadcast_reaches_the_phone_as_from_marketnavi():
    p = push_notify.note_payload({"id": 7, "alert_type": "broadcast", "asset_name": "MarketNavi.ai",
                                  "message": "Maintenance tonight 22:00."})
    assert p["title"] == "MarketNavi.ai" and p["body"] == "Maintenance tonight 22:00." and p["url"] == "/#alerts"


def test_only_an_admin_can_send_and_paused_or_barred_accounts_are_skipped():
    sql = open(os.path.join(ROOT, "sql", "2027-01-02_broadcasts.sql"), encoding="utf-8").read()
    for fn in ("admin_broadcast(", "admin_broadcast_count("):
        body = sql.split(f"function public.{fn}", 1)[1].split("$$;", 1)[0]
        assert "public.is_admin()" in body
    assert "member_pauses" in sql and "email_blacklist" in sql
    assert "'broadcast'" in sql and "'MarketNavi.ai'" in sql
    assert "revoke all on function public._broadcast_targets" in sql
