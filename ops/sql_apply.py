"""Apply SQL: runs each new file in sql/ against the live database once, after it is merged into main (20 Dec 2026,
Angus: "It seems really pointless me being the SQL monkey"). Security-reviewed before it went live.

- Runs from .github/workflows/sql-apply.yml only, in the GitHub Environment "production-db" (main branch only), whose
  secret SUPABASE_DB_URL is the database's connection string (Supabase › Connect › Session pooler). The repository is
  public: this prints file names, counts, SQLSTATE codes and, for errors about the file's own text, the database's
  one-line reason; never a value, a row, a traceback or the connection string.
- Each file runs once, in name order, all or nothing: inside one transaction, rolled back whole if any statement fails.
  A file that manages its own transaction (one BEGIN ... COMMIT) runs as written; one with more than one COMMIT is
  refused, as it could half apply.
- What has run is kept in ops.sql_runs (a schema the app's API doesn't serve). Files listed in ops/sql_run_by_hand.txt
  were run by hand in the SQL editor: they are recorded as done and never run.
- A file that could lose data or open data up (see needs_yes) runs only once Angus has said yes to it in chat and it is
  listed in ops/sql_approved.txt with its sha256, so his yes covers exactly that text. This guards against accidents;
  it is a process rule, not a lock.
- The first refused or failed file stops the run, so nothing after it runs out of order. A file that changed after the
  workflow ran it stops the run too: changes go in a new file.
"""

from __future__ import annotations

import hashlib
import os
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
SQL = ROOT / "sql"
BY_HAND = ROOT / "ops" / "sql_run_by_hand.txt"
APPROVED = ROOT / "ops" / "sql_approved.txt"

SETUP = """
create schema if not exists ops;
revoke all on schema ops from public, anon, authenticated;
create table if not exists ops.sql_runs (
    file text primary key,
    sha256 text not null,
    how text not null check (how in ('workflow', 'by_hand')),
    run_url text,
    applied_at timestamptz not null default now()
);
revoke all on ops.sql_runs from public, anon, authenticated;
"""

_COMMENTS = re.compile(r"--[^\n]*|/\*.*?\*/", re.S)
_DOLLAR = re.compile(r"\$([A-Za-z_][A-Za-z0-9_]*|)\$.*?\$\1\$", re.S)   # the tag group always takes part (an empty tag too), so \1 matches $$
_QUOTED = re.compile(r"'(?:[^']|'')*'")
_DO = re.compile(r"\bdo\s+(?:language\s+\w+\s+)?(\$([A-Za-z_][A-Za-z0-9_]*|)\$)(.*?)\1", re.S | re.I)

# Anywhere in the statements (outside function bodies, comments and quoted text), each of these needs Angus's yes.
_ALWAYS = [
    (re.compile(r"\bdelete\s+from\b", re.I), "DELETE"),
    (re.compile(r"\btruncate\b", re.I), "TRUNCATE"),
    (re.compile(r"\bdrop\s+(?:table|schema|database|owned)\b", re.I), "DROP TABLE / SCHEMA / OWNED"),
    (re.compile(r"\bdrop\s+column\b", re.I), "DROP COLUMN"),
    (re.compile(r"\bdisable\s+row\s+level\s+security\b", re.I), "DISABLE ROW LEVEL SECURITY"),
    (re.compile(r"\bdrop\s+[^;]*\bcascade\b", re.I), "DROP ... CASCADE"),
    (re.compile(r"\bmerge\s+into\b", re.I), "MERGE"),
    (re.compile(r"\bbypassrls\b", re.I), "BYPASSRLS"),
    (re.compile(r"\bno\s+force\s+row\s+level\s+security\b", re.I), "NO FORCE ROW LEVEL SECURITY"),
    (re.compile(r"\bdrop\s+trigger\s+[^;]*\bon\s+auth\.", re.I), "DROP TRIGGER on auth"),
    (re.compile(r"\bgrant\s+[^;]*?\bon\s+(?:table\s+|all\s+tables\s+)?[^;]*?\bto\s+[^;]*?\b(?:anon|public)\b", re.I),
     "GRANT ON A TABLE TO anon / public"),
]
_DROPPED = re.compile(r"\bdrop\s+(policy|view|materialized\s+view)\s+(?:if\s+exists\s+)?(\"?[\w.]+\"?)", re.I)


def _strip(text: str) -> str:
    return _QUOTED.sub("''", _COMMENTS.sub(" ", text))


def bare(text: str) -> str:
    """The file's statements with comments, function bodies and quoted text taken out."""
    no_comments = _COMMENTS.sub(" ", text)
    return _QUOTED.sub("''", _DOLLAR.sub("$$", no_comments))


def _check(statements: str) -> str | None:
    for pattern, name in _ALWAYS:
        if pattern.search(statements):
            return name
    for kind, name in _DROPPED.findall(statements):
        # "drop policy x on t; create policy x ..." (the usual way to replace one) is fine; a drop with no new one isn't
        made = re.compile(r"\bcreate\s+(?:or\s+replace\s+)?" + r"\s+".join(kind.split()) + r"\s+" + re.escape(name)
                          + r"(?![\w.])", re.I)
        if not made.search(statements):
            return f"DROP {kind.upper()} without making it again"
    for stmt in statements.split(";"):
        s = stmt.strip()
        if re.search(r"\bupdate\s+(?:only\s+)?[\w.\"]+(?:\s+(?:as\s+)?\w+)?\s+set\b", s, re.I) and not re.search(r"\bwhere\b", s, re.I):
            return "UPDATE without WHERE"
    return None


def needs_yes(text: str) -> str | None:
    """Why this file needs Angus's yes, or None. DO blocks run at once, so their bodies are checked as statements;
    function bodies only define code for later, so they aren't."""
    no_comments = _COMMENTS.sub(" ", text)
    for m in _DO.finditer(no_comments):
        why = _check(_strip(m.group(3)))
        if why:
            return why + " (in a DO block)"
    return _check(bare(text))


risky = needs_yes   # the older name


def commits(text: str) -> int:
    return len(re.findall(r"(?:^|;)\s*commit\s*;", bare(text), re.I))


def own_transaction(text: str) -> bool:
    return bool(re.search(r"(?:^|;)\s*(?:begin|start\s+transaction|commit)\s*;", bare(text), re.I))


def listed(path: pathlib.Path) -> dict[str, str]:
    """{file name: the rest of its line before any # note} from a list file."""
    out = {}
    if path.exists():
        for ln in path.read_text().splitlines():
            parts = ln.split("#", 1)[0].split()
            if parts:
                out[parts[0]] = parts[1] if len(parts) > 1 else ""
    return out


def by_hand() -> set[str]:
    return set(listed(BY_HAND))


def approved(name: str, text: str) -> bool:
    return listed(APPROVED).get(name, "").lower() == sha(text)


def sha(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def short(exc: Exception) -> str:
    """A reason safe for a public log. Errors about the file's own text (SQLSTATE class 42: syntax, a missing table or
    column) give the database's one-line reason; any other only its SQLSTATE and kind, as their wording can quote
    values (a unique key, a trigger's message)."""
    diag = getattr(exc, "diag", None)
    code = (getattr(diag, "sqlstate", None) or "") if diag else ""
    if code.startswith("42"):
        line = getattr(diag, "message_primary", None) or ""
        return f"{code}: {line}"[:300]
    return f"{code + ': ' if code else ''}{type(exc).__name__}"


def run(conn, files, hand, run_url) -> int:
    conn.execute("set statement_timeout = '5min'; set lock_timeout = '15s'")
    conn.execute(SETUP)
    done = {r[0]: (r[1], r[2]) for r in conn.execute("select file, sha256, how from ops.sql_runs").fetchall()}
    recorded = 0
    for p in files:
        if p.name in hand and p.name not in done:
            conn.execute("insert into ops.sql_runs (file, sha256, how) values (%s, %s, 'by_hand') on conflict do nothing",
                         (p.name, sha(p.read_text())))
            done[p.name] = (sha(p.read_text()), "by_hand")
            recorded += 1
    if recorded:
        print(f"Recorded {recorded} file(s) run by hand.")
    for p in files:
        if p.name in done and done[p.name][1] == "workflow" and done[p.name][0] != sha(p.read_text()):
            print(f"::error::{p.name} changed after it ran. It isn't run again: put the change in a new file and put this "
                  "one back as it was. Stopped here.")
            return 1
    todo = [p for p in files if p.name not in done]
    if not todo:
        print("Nothing new to run.")
        return 0
    for i, p in enumerate(todo):
        text = p.read_text()
        left = len(todo) - i - 1
        why = needs_yes(text)
        if why and not approved(p.name, text):
            print(f"::error::{p.name} has {why}, so it needs Angus's yes in chat, then a line in ops/sql_approved.txt "
                  f"with this file's sha256 ({sha(text)}). Stopped here; {left} later file(s) wait.")
            return 1
        own = own_transaction(text)
        if own and commits(text) > 1:
            print(f"::error::{p.name} commits more than once, so it could half apply. Split it into one file per "
                  f"transaction. Stopped here; {left} later file(s) wait.")
            return 1
        record = ("insert into ops.sql_runs (file, sha256, how, run_url) values (%s, %s, 'workflow', %s)",
                  (p.name, sha(text), run_url))
        try:
            if own:
                conn.execute(text)
                conn.execute(*record)
            else:
                with conn.transaction():
                    conn.execute(text)
                    conn.execute(*record)
        except Exception as exc:   # noqa: BLE001 - reported briefly, then the run stops
            what = "may have partly applied (it manages its own transaction)" if own else "failed and was rolled back"
            print(f"::error::{p.name} {what}: {short(exc)}. Stopped here; {left} later file(s) wait.")
            return 1
        print(f"Ran {p.name}.")
    print(f"Done: {len(todo)} file(s) run.")
    return 0


def main() -> int:
    url = os.environ.get("SUPABASE_DB_URL", "").strip()
    if not url:
        print("::warning::SUPABASE_DB_URL isn't set yet, so nothing ran. New SQL files still need running by hand.")
        return 0
    run_url = os.environ.get("RUN_URL") or None
    import psycopg

    files = sorted(SQL.glob("*.sql"))
    try:
        conn = psycopg.connect(url, autocommit=True, connect_timeout=20, application_name="sql-apply")
    except Exception as exc:   # noqa: BLE001 - its text names the host and user, so only a plain reason is printed
        words = str(exc).lower()
        why = ("the password was refused" if "password" in words else "the address wasn't reached" if
               ("timeout" in words or "could not translate" in words or "network" in words) else type(exc).__name__)
        print(f"::error::Couldn't connect to the database: {why}. Check the SUPABASE_DB_URL secret (Session pooler).")
        return 1
    try:
        with conn:
            return run(conn, files, by_hand(), run_url)
    except Exception as exc:   # noqa: BLE001 - never a traceback in a public log
        print(f"::error::The run stopped: {short(exc)}.")
        return 1


if __name__ == "__main__":
    sys.exit(main())
