"""Other members must never read profiles.country (security review, 21 Dec 2026): no SQL file may grant table-wide
select on public.profiles after the fix, and the column grant must leave out country."""
import glob
import re

GRANT = re.compile(r"grant\s+([^;]*?)\s+on\s+(?:table\s+)?public\.profiles\s+to\s+authenticated", re.I | re.S)


def _files():
    return ["supabase_rls.sql"] + sorted(glob.glob("sql/*.sql"))


def test_no_table_wide_select_on_profiles():
    for f in _files():
        for m in GRANT.finditer(open(f).read()):
            privs = m.group(1)
            # a column list is in brackets; table-wide select is "select" without one
            assert not re.search(r"\bselect\b(?!\s*\()", privs, re.I), (f, privs)


def test_country_not_in_profile_column_grants():
    seen = 0
    for f in _files():
        for m in GRANT.finditer(open(f).read()):
            cols = re.search(r"select\s*\(([^)]*)\)", m.group(1), re.I)
            if cols:
                seen += 1
                assert "country" not in cols.group(1), f
    assert seen >= 2
