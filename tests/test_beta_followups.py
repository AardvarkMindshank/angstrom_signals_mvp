"""The day-3 nudge and the day-7 check-in (8 Dec 2026): each sent once, claimed before sending, released on failure."""
import beta_emails
import beta_worker


class Q:
    def __init__(self, db, table):
        self.db, self.table, self.patch, self.where = db, table, None, {}

    def update(self, patch):
        self.patch = patch
        return self

    def eq(self, k, v):
        self.where[k] = ("eq", v)
        return self

    def is_(self, k, v):
        self.where[k] = ("null", None)
        return self

    def execute(self):
        rows = [r for r in self.db.tables[self.table]
                if all((r.get(k) is None) if op == "null" else r.get(k) == v for k, (op, v) in self.where.items())]
        for r in rows:
            r.update(self.patch)
        return type("R", (), {"data": [dict(r) for r in rows]})()


class DB:
    def __init__(self, due, access):
        self.due, self.tables = due, {"beta_access": access}

    def rpc(self, name, *a):
        assert name == "beta_followups_due"
        return type("X", (), {"execute": lambda s: type("R", (), {"data": list(self.due)})()})()

    def table(self, name):
        return Q(self, name)


def test_nudge_and_checkin_sent_once():
    access = [{"email": "a@x.com", "nudged_at": None, "checkin_at": None},
              {"email": "b@x.com", "nudged_at": None, "checkin_at": None}]
    db = DB([{"email": "a@x.com", "kind": "nudge", "name": "Ann Lee"},
             {"email": "b@x.com", "kind": "checkin", "name": "Bob"}], access)
    sent = []
    send = lambda to, subject, page, plain, reply_to="": sent.append((to, subject, reply_to)) or True
    assert beta_worker.send_beta_followups(db, send=send, link=lambda s, a: "https://link") == 2
    assert {s[1] for s in sent} == {"Your MarketNavi seat is waiting", "One week in: two quick questions"}
    assert all(s[2] == "support@marketnavi.ai" for s in sent)
    assert access[0]["nudged_at"] and access[1]["checkin_at"] and access[0]["checkin_at"] is None
    # A second run finds them already claimed.
    assert beta_worker.send_beta_followups(db, send=send, link=lambda s, a: "") == 0


def test_failed_send_is_released():
    access = [{"email": "a@x.com", "nudged_at": None, "checkin_at": None}]
    db = DB([{"email": "a@x.com", "kind": "nudge", "name": ""}], access)
    assert beta_worker.send_beta_followups(db, send=lambda *a, **k: False, link=lambda s, a: "") == 0
    assert access[0]["nudged_at"] is None


def test_emails_read_well():
    _, page, plain = beta_emails.nudge_email("Ann Lee", "https://link", "https://app")
    assert "Hi Ann" in plain and "https://link" in plain and "first ten minutes" in plain
    _, page, plain = beta_emails.checkin_email("", "https://app.marketnavi.ai/#help/feedback")
    assert "confused you" in plain and "#help/feedback" in plain
    _, page, plain = beta_emails.welcome_email("Ann", "https://app", link="https://link")
    assert "first ten minutes" in plain and "watchlist" in plain
