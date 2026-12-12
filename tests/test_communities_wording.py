import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[1]


def test_database_notifications_use_community_wording():
    sql = (ROOT / "supabase_rls.sql").read_text(encoding="utf-8")
    migration = (ROOT / "sql" / "2026-11-03_communities_wording.sql").read_text(encoding="utf-8")
    for text in (sql, migration):
        assert "' invited you to the community '" in text and "' joined your community '" in text
        assert "' invited you to the group '" not in text and "' joined your group '" not in text
