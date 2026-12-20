"""ops/sql_apply.py: which files need Angus's yes, and its lists (no database needed)."""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "ops"))
import sql_apply as sa  # noqa: E402


def test_function_bodies_comments_and_text_are_fine():
    text = ("create function f() returns void language sql as $$ delete from x; $$;\n"
            "create function g() returns void language plpgsql as $body$ begin truncate t; end $body$;\n"
            "-- delete from y\nselect 'delete from z';\n"
            "drop policy if exists \"p\" on t; create policy \"p\" on t for select using (true);\n"
            "drop function if exists f(); grant execute on function f() to authenticated;\n"
            "update t set x = 1 where id = 2;")
    assert sa.needs_yes(text) is None and not sa.own_transaction(text)


def test_what_needs_a_yes():
    assert sa.needs_yes("select 1; delete from t where id = 1;") == "DELETE"
    assert sa.needs_yes("with d as (delete from t returning *) select count(*) from d;") == "DELETE"
    assert sa.needs_yes("do $$ begin delete from t; end $$;") == "DELETE (in a DO block)"
    assert sa.needs_yes("do $$ begin update t set x = null; end $$;") == "UPDATE without WHERE (in a DO block)"
    assert sa.needs_yes("truncate t;") == "TRUNCATE"
    assert sa.needs_yes("drop table if exists t;") == "DROP TABLE / SCHEMA / OWNED"
    assert sa.needs_yes("alter table a drop column b;") == "DROP COLUMN"
    assert sa.needs_yes("update t set x = null;") == "UPDATE without WHERE"
    assert sa.needs_yes("drop policy if exists p on t;") == "DROP POLICY without making it again"
    assert sa.needs_yes("drop view v;").startswith("DROP VIEW")
    assert sa.needs_yes("alter table t disable row level security;") == "DISABLE ROW LEVEL SECURITY"
    assert sa.needs_yes("grant select on public.t to anon;") == "GRANT ON A TABLE TO anon / public"
    assert sa.needs_yes("drop type k cascade;") == "DROP ... CASCADE"
    assert sa.needs_yes("merge into t using u on t.id = u.id when matched then delete;") == "MERGE"
    assert sa.needs_yes("alter role r bypassrls;") == "BYPASSRLS"
    assert sa.needs_yes("alter table t no force row level security;") == "NO FORCE ROW LEVEL SECURITY"
    assert sa.needs_yes("drop trigger if exists x on auth.users; create trigger x after insert on auth.users for each row execute function f();") == "DROP TRIGGER on auth"


def test_transactions():
    assert sa.own_transaction("begin;\nselect 1;\ncommit;") and sa.commits("begin; select 1; commit;") == 1
    assert sa.commits("begin; select 1; commit; begin; select 2; commit;") == 2
    assert sa.commits("select case when true then 1 end;") == 0


def test_a_yes_covers_exactly_one_text(tmp_path, monkeypatch):
    f = tmp_path / "approved.txt"
    f.write_text(f"# note\nx.sql {sa.sha('delete from t;')}  # Angus yes 20 Dec\n")
    monkeypatch.setattr(sa, "APPROVED", f)
    assert sa.approved("x.sql", "delete from t;") and not sa.approved("x.sql", "delete from t; delete from u;")
    assert not sa.approved("y.sql", "delete from t;")


def test_the_files_run_by_hand_before_the_workflow_are_listed():
    hand = sa.by_hand()
    assert len(hand) >= 100 and "2026-11-03_capital_flows.sql" in hand and "2027-02-04_feedback_count.sql" in hand


def test_short_reasons_never_quote_values():
    class Diag:
        def __init__(self, code, msg): self.sqlstate, self.message_primary = code, msg
    class E(Exception):
        def __init__(self, code, msg): self.diag = Diag(code, msg)
    assert sa.short(E("42P01", 'relation "x" does not exist')) == '42P01: relation "x" does not exist'
    assert "secret" not in sa.short(E("P0001", "member secret@example.com"))
    assert "Key" not in sa.short(E("23505", "duplicate key value violates unique constraint"))
