"""Shared prices and headline scores, one row per asset.

Every account reads the same row. The background worker replaces prices about
every 5 minutes and sentiment about every 12 hours. A session writes a row
only when that asset is not stored yet.
"""

from __future__ import annotations

import html
import json
import math
import re
import time
from datetime import datetime, timedelta, timezone

import pandas as pd

import price_basis

from score_colours import sentiment_category_score
from sentiment import SENTIMENT_REFRESH_SECONDS, TECHNICAL_REFRESH_SECONDS

try:     # writes ask the database to send nothing back: a saved price history is ~50 KB, and every byte read back
    from postgrest.types import ReturnMethod     # counts towards the monthly egress allowance
    MINIMAL = ReturnMethod.minimal
except Exception:                                # older client, or tests without it
    MINIMAL = "minimal"

SPARKLINE_POINTS = 31
COMMENT_LIMIT = 160
COMMENT_EMOTICONS = ("😀", "🙂", "😐", "🙁", "😮", "🔥", "💩", "🚀", "🌙", "📈", "📉")
_SIDEWAYS_PERCENT = 2.0
_AUTHOR_ID = re.compile(
    r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$"
)


def asset_market_key(kind: str, asset_id: str) -> str:
    """Stable id for one crypto or stock, shared by every account."""
    identity = str(asset_id or "").strip()
    if str(kind) == "Stock":
        identity = identity.upper()
    else:
        identity = identity.lower()
    return f"{kind}|{identity}"


def recent_closes(values, limit: int = SPARKLINE_POINTS) -> list[float]:
    """Last daily closes, oldest first. Skips blanks."""
    if isinstance(values, str):
        try:
            values = json.loads(values)
        except json.JSONDecodeError:
            return []
    try:
        sequence = list(values or [])
    except TypeError:
        return []
    cleaned = []
    for value in sequence:
        try:
            number = float(value)
        except (TypeError, ValueError):
            continue
        if number == number:
            cleaned.append(round(number, 6))
    return cleaned[-limit:]


def sentiment_crowd(supabase, keys: list[str]) -> dict[str, dict]:
    """Agree and disagree counts for the current sentiment. Empty if the function is missing."""
    wanted = [key for key in keys if key]
    if not wanted:
        return {}
    try:
        response = supabase.rpc("sentiment_crowd", {"asset_keys": wanted}).execute()
    except Exception as exc:
        _warn(exc)
        return {}
    counts = {}
    for row in response.data or []:
        key = row.get("asset_key")
        if not key:
            continue
        try:
            mine = int(row.get("my_vote"))
        except (TypeError, ValueError):
            mine = None
        try:
            alt_count = int(row.get("alt_count") or 0)
        except (TypeError, ValueError):
            alt_count = 0
        counts[str(key)] = {
            "up": int(row.get("thumbs_up") or 0),
            "down": int(row.get("thumbs_down") or 0),
            "mine": mine,
            "alt_count": alt_count,
            "alt_avg": _optional_number(row.get("alt_avg")),
            "alt_spread": _optional_number(row.get("alt_spread")),
            "alt": _optional_number(row.get("my_alt")),
        }
    return counts


def _optional_number(value):
    try:
        if value is None or value == "":
            return None
        number = float(value)
    except (TypeError, ValueError):
        return None
    if number != number:
        return None
    return number


def market_mood_crowd(supabase, keys: list[str]) -> dict[str, dict]:
    """Agree and disagree counts for the current market sentiment. Empty if the function is missing."""
    wanted = [key for key in keys if key in ("crypto", "stock")]
    if not wanted:
        return {}
    try:
        response = supabase.rpc("market_mood_crowd", {"market_keys": wanted}).execute()
    except Exception as exc:
        _warn(exc)
        return {}
    counts = {}
    for row in response.data or []:
        key = row.get("market_key")
        if key not in ("crypto", "stock"):
            continue
        try:
            mine = int(row.get("my_vote"))
        except (TypeError, ValueError):
            mine = None
        try:
            alt_count = int(row.get("alt_count") or 0)
        except (TypeError, ValueError):
            alt_count = 0
        counts[str(key)] = {
            "up": int(row.get("thumbs_up") or 0),
            "down": int(row.get("thumbs_down") or 0),
            "mine": mine,
            "alt_count": alt_count,
            "alt_avg": _optional_number(row.get("alt_avg")),
            "alt_spread": _optional_number(row.get("alt_spread")),
            "alt": _optional_number(row.get("my_alt")),
        }
    return counts


def tides_crowd(supabase, since: str) -> dict:
    """Agree and disagree counts for the Tide's current reading, which began on `since`
    (sql/2026-11-26_tides_takes.sql), in the same shape as market_mood_crowd. Empty if the function is missing."""
    try:
        rows = supabase.rpc("tides_crowd", {"p_since": str(since)}).execute().data or []
    except Exception as exc:
        _warn(exc)
        return {}
    row = rows[0] if rows else {}
    try:
        mine = int(row.get("my_vote"))
    except (TypeError, ValueError):
        mine = None
    try:
        alt_count = int(row.get("alt_count") or 0)
    except (TypeError, ValueError):
        alt_count = 0
    return {"up": int(row.get("thumbs_up") or 0), "down": int(row.get("thumbs_down") or 0), "mine": mine,
            "alt_count": alt_count, "alt_avg": _optional_number(row.get("alt_avg")),
            "alt_spread": _optional_number(row.get("alt_spread")), "alt": _optional_number(row.get("my_alt"))}


def set_tides_vote(supabase, user_id, since: str, vote, alt_score=None) -> None:
    """Save this account's take on the Tide's current reading (which began on `since`). None clears it; on 👎 an
    own score (0..100 stored)."""
    if vote not in (1, -1):
        supabase.table("tides_votes").delete().eq("user_id", str(user_id)).eq("since", str(since)).execute()
        return
    score = None
    if vote == -1 and alt_score is not None:
        number = _optional_number(alt_score)
        if number is not None and 0 <= number <= 100:
            score = int(number)
    supabase.table("tides_votes").upsert(
        {"user_id": str(user_id), "since": str(since), "vote": int(vote), "alt_score": score},
        on_conflict="user_id,since",
    ).execute()


def tides_reset(supabase, since: str) -> None:
    """Clear the takes and comments on earlier Tide readings (the Tide changed). Quiet if the function is missing."""
    try:
        supabase.rpc("tides_reset", {"p_since": str(since)}).execute()
    except Exception as exc:
        _warn(exc)


def set_market_mood_vote(supabase, user_id, market_key: str, sentiment_at, vote, alt_score=None) -> None:
    """Save this account's thumb for the current market sentiment. None clears it."""
    if market_key not in ("crypto", "stock"):
        return
    if vote not in (1, -1):
        supabase.table("market_mood_votes").delete().eq("user_id", str(user_id)).eq("market_key", market_key).execute()
        return
    if not sentiment_at:
        return
    score = None
    if vote == -1 and alt_score is not None:
        number = _optional_number(alt_score)
        if number is not None and 0 <= number <= 100:
            score = int(number)
    supabase.table("market_mood_votes").upsert(
        {
            "user_id": str(user_id),
            "market_key": market_key,
            "sentiment_at": sentiment_at,
            "vote": int(vote),
            "alt_score": score,
        },
        on_conflict="user_id,market_key",
    ).execute()


def set_sentiment_vote(supabase, user_id, kind: str, asset_id: str, sentiment_at, vote, alt_score=None) -> None:
    """Save this account's thumb for the current sentiment. None clears it."""
    key = asset_market_key(kind, asset_id)
    if vote not in (1, -1):
        supabase.table("sentiment_votes").delete().eq("user_id", str(user_id)).eq("asset_key", key).execute()
        return
    if not sentiment_at:
        return
    score = None
    if vote == -1 and alt_score is not None:
        number = _optional_number(alt_score)
        if number is not None and 0 <= number <= 100:
            score = int(number)
    supabase.table("sentiment_votes").upsert(
        {
            "user_id": str(user_id),
            "asset_key": key,
            "sentiment_at": sentiment_at,
            "vote": int(vote),
            "alt_score": score,
        },
        on_conflict="user_id,asset_key",
    ).execute()


def _social_points(row) -> int:
    """The author's social score. Zero when the column is missing or blank."""
    try:
        points = int((row or {}).get("social_score") or 0)
    except (TypeError, ValueError):
        return 0
    return points if points > 0 else 0


def _author_id(row) -> str:
    """The account behind a note. Empty until the feed returns an id."""
    text = str((row or {}).get("author_id") or "").strip().lower()
    return text if _AUTHOR_ID.fullmatch(text) else ""


def _public_avatar(url) -> str:
    cleaned = str(url or "").strip()
    if (
        not cleaned.startswith("https://")
        or len(cleaned) > 500
        or any(mark in cleaned for mark in (" ", '"', "'", "<", ">", "\\"))
    ):
        return ""
    return cleaned


def _comment_time(value) -> str:
    if hasattr(value, "isoformat"):
        return value.isoformat()
    return str(value or "")


def _recent_comment(value, hours: int = 12) -> bool:
    try:
        when = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except (TypeError, ValueError):
        return True
    if when.tzinfo is None:
        when = when.replace(tzinfo=timezone.utc)
    return datetime.now(timezone.utc) - when <= timedelta(hours=hours)


def _comment_groups(supabase, keys: list[str]) -> dict[str, list] | None:
    """Comments for these assets. An empty key list asks for every asset. None when the call fails."""
    try:
        response = supabase.rpc("sentiment_comments", {"asset_keys": keys}).execute()
    except Exception as exc:
        _warn(exc)
        return None
    grouped: dict[str, list] = {}
    for row in response.data or []:
        key = str(row.get("asset_key") or "")
        text = " ".join(str(row.get("body") or "").split())
        if not key or not text:
            continue
        # The classic app shows the last 12 hours (Tides: until the Tide changes); since 5 Dec 2026 the database keeps
        # earlier comments too, for the new app's Community tab.
        if key != "Tides|macro" and not _recent_comment(row.get("created_at")):
            continue
        try:
            note_id = int(row.get("id"))
        except (TypeError, ValueError):
            note_id = None
        try:
            vote = int(row.get("my_vote"))
        except (TypeError, ValueError):
            vote = 0
        if vote not in (1, -1):
            vote = 0
        grouped.setdefault(key, []).append({
            "id": note_id,
            "user": _author_id(row),
            "name": " ".join(str(row.get("author_name") or "Member").split())[:40] or "Member",
            "social": _social_points(row),
            "avatar": _public_avatar(row.get("avatar_url")),
            "at": _comment_time(row.get("created_at")),
            "text": text[:COMMENT_LIMIT],
            "mine": bool(row.get("mine")),
            "up": int(row.get("thumbs_up") or 0),
            "down": int(row.get("thumbs_down") or 0),
            "vote": vote,
            "score": _optional_number(row.get("responded_score")),
            "summary": _short_summary(row.get("responded_summary")),
        })
    return grouped


def sentiment_comment_lists(supabase, keys: list[str], every: bool = False) -> dict[str, list]:
    """Comments from the last 12 hours, newest first. Empty when the function is missing."""
    wanted = [key for key in keys if key]
    drop_expired_sentiment_comments(supabase)
    if every:
        grouped = _comment_groups(supabase, [])
        if grouped is not None:
            return grouped
    if not wanted:
        return {}
    return _comment_groups(supabase, wanted) or {}


def with_emoticon(text, face: str, limit: int = COMMENT_LIMIT) -> str:
    """Add one of the simple faces, with a space before it when the note already has words."""
    current = str(text or "")
    if face not in COMMENT_EMOTICONS:
        return current
    gap = "" if (not current or current[-1].isspace()) else " "
    if len(current) + len(gap) + len(face) <= limit:
        return current + gap + face
    if len(current) + len(face) <= limit:
        return current + face
    return current


def set_sentiment_comment(
    supabase, user_id, kind: str, asset_id: str, sentiment_at, body: str,
    responded_score=None, responded_summary: str = "",
) -> None:
    """Save this account's short comment and the sentiment it was answering. Blank removes it."""
    key = asset_market_key(kind, asset_id)
    text = " ".join(str(body or "").split())[:COMMENT_LIMIT]
    if not text:
        q = supabase.table("sentiment_comments").delete().eq("user_id", str(user_id)).eq("asset_key", key)
        if sentiment_at:                         # only this reading's: comments on earlier readings are kept
            q = q.eq("sentiment_at", sentiment_at)
        q.execute()
        return
    if not sentiment_at:
        return
    summary = _short_summary(responded_summary)
    row = {
        "user_id": str(user_id),
        "asset_key": key,
        "sentiment_at": sentiment_at,
        "body": text,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "responded_score": _optional_number(responded_score),
        "responded_summary": summary or None,
    }
    try:  # one comment per member per reading (sql/2027-01-05)
        supabase.table("sentiment_comments").upsert(row, on_conflict="user_id,asset_key,sentiment_at").execute()
    except Exception as exc:
        if "42P10" not in str(exc):
            raise
        supabase.table("sentiment_comments").upsert(row, on_conflict="user_id,asset_key").execute()  # before that SQL


_LAST_DROP = 0.0


def drop_expired_sentiment_comments(supabase) -> None:
    """Delete comments older than 12 hours. Leaves newer notes when a score refreshes.
    Comments last 12 hours, so clearing once a minute is plenty."""
    global _LAST_DROP
    now = time.time()
    if now - _LAST_DROP < 60:
        return
    _LAST_DROP = now
    try:
        supabase.rpc("drop_expired_sentiment_comments").execute()
    except Exception as exc:
        _warn(exc)


def comment_balloon(comments, asset_key: str) -> str:
    """A speech balloon that opens the social signals stream. Empty when nobody has commented."""
    count = 0
    for note in comments or []:
        if " ".join(str((note or {}).get("text") or "").split()):
            count += 1
    if not count or not asset_key:
        return ""
    safe_key = html.escape(str(asset_key), quote=True)
    return (
        f"<button type='button' data-stream-key='{safe_key}' "
        "title='Open the social signals stream' "
        "style='background:#f8fafc;border:1px solid #d1d5db;border-radius:999px;"
        "padding:2px 10px;margin:0;cursor:pointer;font:inherit;font-weight:600;color:#111827;'>"
        f"💬 {count}</button>"
    )


def _sentiment_side(score) -> str:
    # Judged on the number shown (-100..+100), with the original 53 / 47 lines (+6 / -6 shown).
    number = sentiment_category_score(score)
    if number is None:
        return ""
    if number >= 53:
        return "positive"
    if number < 47:
        return "negative"
    return "mixed"


def _coverage_label(score) -> str:
    # The original 60 / 53 / 47 / 40 lines, shown as +20 / +6 / -6 / -20, judged on the number shown.
    number = sentiment_category_score(score)
    if number is None:
        return ""
    if number >= 60:
        return "Bullish coverage"
    if number >= 53:
        return "Mildly bullish coverage"
    if number >= 47:
        return "Mixed coverage"
    if number >= 40:
        return "Mildly bearish coverage"
    return "Bearish coverage"


def _short_summary(text, limit: int = 220) -> str:
    cleaned = " ".join(str(text or "").split())
    if len(cleaned) <= limit:
        return cleaned
    cut = cleaned[:limit].rsplit(" ", 1)[0]
    return (cut or cleaned[:limit]).rstrip(".,;:") + "…"


CHAT_NOTE_KEYS = ("id", "user", "name", "social", "avatar", "text", "at", "mine", "up", "down", "vote",
                  "audience", "group", "group_name", "to", "to_name")
CHAT_AUDIENCES = ("public", "group", "direct")


def _chat_audience(row) -> dict:
    """Who a chat note is for (17 Nov 2026): everyone, one community, or one person. Older feeds have no audience:
    public."""
    audience = str((row or {}).get("audience") or "public")
    if audience not in CHAT_AUDIENCES:
        audience = "public"
    try:
        group = int(row.get("group_id")) if row.get("group_id") is not None else None
    except (TypeError, ValueError):
        group = None
    to = str(row.get("recipient_id") or "").strip().lower()
    return {
        "audience": audience,
        "group": group if audience == "group" else None,
        "group_name": " ".join(str(row.get("group_name") or "").split())[:60] if audience == "group" else "",
        "to": to if audience == "direct" and _AUTHOR_ID.fullmatch(to) else "",
        "to_name": (" ".join(str(row.get("recipient_name") or "Member").split())[:40] or "Member")
        if audience == "direct" else "",
    }


def load_chat(supabase) -> list[dict] | None:
    """Newest chat threads, replies oldest first. None when the chat tables are missing."""
    try:
        response = supabase.rpc("chat_feed").execute()
    except Exception:
        return None
    notes = []
    for row in response.data or []:
        text = " ".join(str(row.get("body") or "").split())
        try:
            message_id = int(row.get("id"))
        except (TypeError, ValueError):
            continue
        if not text:
            continue
        parent = row.get("parent_id")
        try:
            parent_id = int(parent) if parent is not None else None
        except (TypeError, ValueError):
            parent_id = None
        try:
            vote = int(row.get("my_vote"))
        except (TypeError, ValueError):
            vote = 0
        if vote not in (1, -1):
            vote = 0
        notes.append({
            "id": message_id,
            "parent": parent_id,
            "user": _author_id(row),
            "name": " ".join(str(row.get("author_name") or "Member").split())[:40] or "Member",
            "social": _social_points(row),
            "avatar": _public_avatar(row.get("avatar_url")),
            "text": text[:COMMENT_LIMIT],
            "at": _comment_time(row.get("created_at")),
            "mine": bool(row.get("mine")),
            "up": int(row.get("thumbs_up") or 0),
            "down": int(row.get("thumbs_down") or 0),
            "vote": vote,
            **_chat_audience(row),
        })
    roots: dict[int, dict] = {}
    ordered = []
    for note in notes:
        if note["parent"] is not None:
            continue
        item = {key: note[key] for key in CHAT_NOTE_KEYS}
        item["replies"] = []
        roots[note["id"]] = item
        ordered.append(item)
    for note in notes:
        parent = roots.get(note["parent"])
        if parent is None:
            continue
        parent["replies"].append({
            key: note[key] for key in CHAT_NOTE_KEYS
        })
    ordered.sort(key=lambda item: item["at"], reverse=True)
    for item in ordered:
        item["replies"].sort(key=lambda reply: reply["at"])
    return ordered


def chat_audience_fields(to) -> dict:
    """The audience columns for a new top-level chat note, from the panel's {"kind", "id"}: everyone (the default),
    a community, or one person. Anything malformed falls back to everyone only when it asked for everyone; a bad
    community or person is refused, so a private note is never posted publicly by mistake."""
    to = to if isinstance(to, dict) else {}
    kind = str(to.get("kind") or "public")
    if kind == "group":
        try:
            group = int(to.get("id"))
        except (TypeError, ValueError):
            raise ValueError("That community could not be found.")
        if group <= 0:
            raise ValueError("That community could not be found.")
        return {"audience": "group", "group_id": group}
    if kind == "direct":
        person = str(to.get("id") or "").strip().lower()
        if not _AUTHOR_ID.fullmatch(person):
            raise ValueError("That person could not be found.")
        return {"audience": "direct", "recipient_id": person}
    if kind != "public":
        raise ValueError("Choose who the comment is for.")
    return {}


def post_chat(supabase, user_id, body: str, parent_id: int | None = None, to=None) -> None:
    """Add a chat comment, or a reply to a top-level comment. Blank does nothing. `to` picks the audience of a new
    comment; a reply always keeps the audience of the comment it answers (the database sets it)."""
    text = " ".join(str(body or "").split())[:COMMENT_LIMIT]
    if not text:
        return
    payload = {"user_id": str(user_id), "body": text}
    if not parent_id:
        payload.update(chat_audience_fields(to))
    if parent_id:
        found = (
            supabase.table("chat_messages")
            .select("id,parent_id")
            .eq("id", int(parent_id))
            .limit(1)
            .execute()
        )
        rows = found.data or []
        if not rows or rows[0].get("parent_id") is not None:
            raise ValueError("Reply to a top-level comment.")
        payload["parent_id"] = int(parent_id)
    supabase.table("chat_messages").insert(payload).execute()


def find_people(supabase, typed: str) -> list[dict]:
    """Members whose display name matches what was typed (two letters or more), for starting a private chat."""
    typed = " ".join(str(typed or "").split())[:40]
    if len(typed) < 2:
        return []
    try:
        rows = supabase.rpc("chat_find_people", {"typed": typed}).execute().data or []
    except Exception:
        return []
    out = []
    for row in rows:
        person = str(row.get("id") or "").strip().lower()
        if not _AUTHOR_ID.fullmatch(person):
            continue
        out.append({"id": person, "name": " ".join(str(row.get("name") or "Member").split())[:40] or "Member",
                    "avatar": _public_avatar(row.get("avatar_url")), "social": _social_points(row)})
    return out[:10]


def delete_chat_message(supabase, user_id, message_id: int) -> None:
    """Delete one of your chat notes. A top-level note takes its replies with it."""
    del user_id
    if not message_id:
        return
    supabase.rpc("delete_own_chat_message", {"target_id": int(message_id)}).execute()


def set_chat_vote(supabase, user_id, message_id: int, vote) -> None:
    """Thumb a chat comment, including one you posted. The same thumb again clears it."""
    if not message_id:
        return
    found = (
        supabase.table("chat_messages")
        .select("id")
        .eq("id", int(message_id))
        .limit(1)
        .execute()
    )
    if not (found.data or []):
        return
    if vote not in (1, -1):
        (
            supabase.table("chat_votes")
            .delete()
            .eq("user_id", str(user_id))
            .eq("message_id", int(message_id))
            .execute()
        )
        return
    supabase.table("chat_votes").upsert(
        {"user_id": str(user_id), "message_id": int(message_id), "vote": int(vote)},
        on_conflict="user_id,message_id",
    ).execute()


def _vote_value(row) -> int:
    try:
        vote = int((row or {}).get("my_vote"))
    except (TypeError, ValueError):
        return 0
    return vote if vote in (1, -1) else 0


def sentiment_replies(supabase) -> dict[int, list]:
    """Replies for signal comments that are still in the 12-hour window. Empty when not installed."""
    try:
        response = supabase.rpc("sentiment_replies").execute()
    except Exception:
        return {}
    grouped: dict[int, list] = {}
    for row in response.data or []:
        text = " ".join(str(row.get("body") or "").split())
        try:
            reply_id = int(row.get("id"))
            comment_id = int(row.get("comment_id"))
        except (TypeError, ValueError):
            continue
        if not text:
            continue
        grouped.setdefault(comment_id, []).append({
            "id": reply_id,
            "user": _author_id(row),
            "name": " ".join(str(row.get("author_name") or "Member").split())[:40] or "Member",
            "social": _social_points(row),
            "avatar": _public_avatar(row.get("avatar_url")),
            "text": text[:COMMENT_LIMIT],
            "at": _comment_time(row.get("created_at")),
            "mine": bool(row.get("mine")),
            "up": int(row.get("thumbs_up") or 0),
            "down": int(row.get("thumbs_down") or 0),
            "vote": _vote_value(row),
        })
    for notes in grouped.values():
        notes.sort(key=lambda item: item["at"])
    return grouped


def post_signal_reply(supabase, user_id, comment_id: int, body: str) -> None:
    """Reply to one signal comment. Blank does nothing."""
    text = " ".join(str(body or "").split())[:COMMENT_LIMIT]
    if not text or not comment_id:
        return
    found = (
        supabase.table("sentiment_comments")
        .select("id")
        .eq("id", int(comment_id))
        .limit(1)
        .execute()
    )
    if not (found.data or []):
        raise ValueError("That comment is no longer here.")
    supabase.table("sentiment_replies").insert(
        {"user_id": str(user_id), "comment_id": int(comment_id), "body": text}
    ).execute()


def delete_signal_message(supabase, user_id, message_id: int, kind: str) -> None:
    """Delete one of your signal notes. A comment takes its replies with it."""
    del user_id
    if not message_id:
        return
    supabase.rpc(
        "delete_own_signal_message",
        {"target_id": int(message_id), "target_kind": "reply" if kind == "reply" else "comment"},
    ).execute()


def set_signal_vote(supabase, user_id, message_id: int, vote, kind: str) -> None:
    """Thumb a signal comment or a reply, including one you posted. The same thumb again clears it."""
    if not message_id:
        return
    if kind == "reply":
        table = "sentiment_replies"
        votes = "sentiment_reply_votes"
        column = "reply_id"
    else:
        table = "sentiment_comments"
        votes = "sentiment_comment_votes"
        column = "comment_id"
    found = supabase.table(table).select("id").eq("id", int(message_id)).limit(1).execute()
    if not (found.data or []):
        return
    if vote not in (1, -1):
        supabase.table(votes).delete().eq("user_id", str(user_id)).eq(column, int(message_id)).execute()
        return
    supabase.table(votes).upsert(
        {"user_id": str(user_id), column: int(message_id), "vote": int(vote)},
        on_conflict=f"user_id,{column}",
    ).execute()


def social_stream_items(comments_by_key, shared, names, logos=None, watchlist_keys=None, list_keys=None, replies=None) -> list[dict]:
    """Comments for the slide-in stream, newest first, with the sentiment they answered."""
    items = []
    on_watchlist = {str(key) for key in (watchlist_keys or []) if key}
    lists = {}
    for name, keys in (list_keys or {}).items():
        for key in keys or []:
            if key:
                lists[str(key)] = name
    for key, notes in (comments_by_key or {}).items():
        report, _stored_at = sentiment_from_row((shared or {}).get(key))
        current_score = _optional_number((report or {}).get("score")) if report else None
        current_summary = _short_summary((report or {}).get("summary")) if report else ""
        _kind, _bar, asset_id = str(key).partition("|")
        asset = str((names or {}).get(key) or asset_id or key)
        logo = _public_avatar((logos or {}).get(key))
        for note in notes or []:
            text = " ".join(str((note or {}).get("text") or "").split())
            if not text:
                continue
            score = _optional_number((note or {}).get("score"))
            summary = _short_summary((note or {}).get("summary"))
            if score is None:
                score = current_score
                summary = summary or current_summary
            note_id = note.get("id")
            thread = []
            if note_id is not None:
                thread = list((replies or {}).get(note_id) or [])
            items.append({
                "id": note_id,
                "key": str(key),
                "asset": asset,
                "watchlist": str(key) in on_watchlist,
                "list": lists.get(str(key), ""),
                "logo": logo,
                "side": _sentiment_side(score),
                "score": None if score is None else int(round(score)),
                "coverage": _coverage_label(score),
                "summary": summary,
                "user": str((note or {}).get("user") or ""),
                "name": str((note or {}).get("name") or "Member")[:40] or "Member",
                "social": int((note or {}).get("social") or 0),
                "avatar": _public_avatar((note or {}).get("avatar")),
                "at": str((note or {}).get("at") or ""),
                "text": text[:COMMENT_LIMIT],
                "mine": bool((note or {}).get("mine")),
                "up": int((note or {}).get("up") or 0),
                "down": int((note or {}).get("down") or 0),
                "vote": (note or {}).get("vote") if (note or {}).get("vote") in (1, -1) else 0,
                "replies": thread,
            })
    items.sort(key=lambda item: item["at"], reverse=True)
    return items


def crowd_mark(up, down, active: bool = True, alt_count=0, alt_avg=None, alt_spread=None) -> str:
    """Agree and disagree counts. Hover the down thumb for the crowd's own scores."""
    try:
        up_count = int(up or 0)
        down_count = int(down or 0)
    except (TypeError, ValueError):
        up_count = down_count = 0
    if not active:
        return "<span style='color:#6b7280;' title='No sentiment to react to yet.'>—</span>"
    scored = 0
    try:
        scored = int(alt_count or 0)
    except (TypeError, ValueError):
        scored = 0
    average = _optional_number(alt_avg)
    spread = _optional_number(alt_spread)
    up_title = html.escape(f"{up_count} agree with this sentiment.")
    detail = f"{down_count} disagree."
    if scored >= 1 and average is not None:
        detail = f"{down_count} disagree. {scored} gave their own score."
        if scored >= 2 and spread is not None:
            detail += f" The spread is ±{round(spread * 2)} (on the -100 to +100 scale)."
    detail += " These reset when the sentiment is refreshed."
    slot = (
        "display:inline-block;min-width:4.5ch;text-align:left;"
        "font-variant-numeric:tabular-nums;"
    )
    return (
        "<span style='display:inline-flex;align-items:center;gap:8px;white-space:nowrap;'>"
        f"<span title='{up_title}' style='color:#15803d;font-weight:700;display:inline-flex;align-items:center;gap:4px;'>"
        f"<span>👍</span><span style='{slot}'>{html.escape(_thumb_count_label(up_count))}</span></span>"
        f"<span title='{html.escape(detail)}' style='color:#b91c1c;font-weight:700;display:inline-flex;align-items:center;gap:4px;'>"
        f"<span>👎</span><span style='{slot}'>{html.escape(_thumb_count_label(down_count))}</span></span></span>"
    )


def _thumb_count_label(number: int) -> str:
    """Shown count. Above 100 the label stays '>100' so the thumbs keep their places."""
    return str(number) if number <= 100 else ">100"


def holder_counts(supabase) -> dict[str, int]:
    """Accounts holding each asset. Empty when the count function is not installed yet."""
    try:
        response = supabase.rpc("asset_holder_counts").execute()
    except Exception as exc:
        _warn(exc)
        return {}
    counts = {}
    for row in response.data or []:
        key = row.get("asset_key")
        try:
            number = int(row.get("holders") or 0)
        except (TypeError, ValueError):
            continue
        if key and number > 0:
            counts[str(key)] = number
    return counts


def holders_mark(count) -> str:
    """Up to three people and the count. Above 100 the label reads >100."""
    try:
        number = int(count)
    except (TypeError, ValueError):
        number = 0
    if number <= 0:
        return "<span style='color:#6b7280;'>—</span>"
    person = (
        "<svg width='14' height='14' viewBox='0 0 16 16' aria-hidden='true'>"
        "<circle cx='8' cy='5' r='2.3' fill='#4338ca'/>"
        "<path d='M3.2 13.4c.7-2.5 2.4-3.7 4.8-3.7s4.1 1.2 4.8 3.7' fill='#4338ca'/>"
        "</svg>"
    )
    faces = []
    for index in range(min(number, 3)):
        shift = "margin-left:-7px;" if index else ""
        faces.append(
            "<span style='width:18px;height:18px;border-radius:999px;background:#e0e7ff;"
            "display:inline-flex;align-items:center;justify-content:center;"
            f"border:1.5px solid #ffffff;{shift}'>{person}</span>"
        )
    shown = str(number) if number <= 100 else ">100"
    label = "1 account holds this" if number == 1 else f"{number} accounts hold this"
    return (
        f"<span title='{html.escape(label)}' style='display:inline-flex;align-items:center;gap:6px;'>"
        f"<span style='display:inline-flex;align-items:center;'>{''.join(faces)}</span>"
        f"<span style='font-weight:650;color:inherit;'>{html.escape(shown)}</span></span>"
    )


def trend_tone(percent) -> str:
    """Same colors as the 30-day column. Orange inside ±2%, else green or red."""
    try:
        number = float(percent)
    except (TypeError, ValueError):
        return "#6b7280"
    if number != number:
        return "#6b7280"
    if abs(number) < _SIDEWAYS_PERCENT:
        return "#d97706"
    if number > 0:
        return "#15803d"
    return "#b91c1c"


def sparkline_svg(closes, change_percent=None) -> str:
    """A short line for one table row. Color matches the 30-day percent."""
    values = recent_closes(closes, SPARKLINE_POINTS)
    if len(values) < 2:
        return "<span style='color:#6b7280;'>—</span>"
    width, height, pad = 76, 26, 2
    low, high = min(values), max(values)
    span = high - low or 1.0
    last = len(values) - 1
    points = []
    for index, value in enumerate(values):
        x = pad + (width - 2 * pad) * (index / last)
        y = pad + (height - 2 * pad) * (1 - (value - low) / span)
        points.append(f"{x:.1f},{y:.1f}")
    if change_percent is None:
        start = values[0]
        change_percent = ((values[-1] - start) / abs(start) * 100) if start else 0.0
    color = trend_tone(change_percent)
    return (
        f"<svg width='{width}' height='{height}' viewBox='0 0 {width} {height}' "
        "aria-hidden='true' style='display:block;margin-left:auto;'>"
        f"<polyline fill='none' stroke='{color}' stroke-width='1.6' "
        f"stroke-linejoin='round' stroke-linecap='round' points='{' '.join(points)}'/>"
        "</svg>"
    )


_WARN_EVERY_SECONDS = 600
_LAST_WARNED: dict[str, float] = {}


def _warn_reason(exc: Exception) -> tuple[str, str]:
    """(short label, what to do) for a failed shared-market read or write."""
    text = str(exc).lower()
    if "jwt" in text and ("expired" in text or "invalid" in text):
        return "sign-in expired", "The database session ran out. Logging out and in fixes it."
    if "permission denied" in text or "row-level security" in text or "42501" in text:
        return "not allowed", "The database refused access. Check the policies in supabase_rls.sql."
    if "does not exist" in text or "column" in text or "relation" in text or "pgrst" in text:
        return "table or column missing", "Run the latest supabase_rls.sql in the Supabase SQL editor."
    if "timeout" in text or "timed out" in text or "connection" in text:
        return "connection", "The database did not answer in time."
    return "other", "See the reason below."


def _warn(exc: Exception) -> None:
    """Say why shared market data failed, at most once every ten minutes per kind of failure."""
    label, advice = _warn_reason(exc)
    now = time.time()
    if now - _LAST_WARNED.get(label, 0.0) < _WARN_EVERY_SECONDS:
        return
    _LAST_WARNED[label] = now
    print(f"Shared market data problem ({label}). {advice} Reason: {exc}")


def _canonical_id(kind: str, asset_id: str) -> str:
    identity = str(asset_id or "").strip()
    return identity.upper() if str(kind) == "Stock" else identity.lower()


_PRICE_LIMIT = 500
_SHARED_COLUMNS = (
    "asset_key, closes, logo_url, sentiment_report, sentiment_updated_at, "
    "prices, prices_updated_at"
)
_SHARED_COLUMNS_LEGACY = "asset_key, closes, logo_url, sentiment_report, sentiment_updated_at"
_SHARED_COLUMNS_STATS = (
    _SHARED_COLUMNS
    + ", market_cap, market_rank, market_stats_updated_at, next_earnings, earnings_checked_at"
)
# The first set that the database accepts is remembered, so a missing column costs one failed ask, not one per load.
_COLUMN_TIER = 0
_COLUMN_TIER_SINCE = 0.0
_COLUMN_TIER_RETRY_SECONDS = 600


def _finite(value) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(number):
        return None
    return number


def records_from_frame(frame) -> list[dict]:
    """Daily open, high, low, close, and volume. The last 500 bars are enough to score."""
    if frame is None or getattr(frame, "empty", True):
        return []
    if any(column not in frame.columns for column in ("open", "high", "low", "close")):
        return []
    records = []
    for ts, row in frame.tail(_PRICE_LIMIT).iterrows():
        # A daily bar keeps the date of its own market (29 Nov 2026): Frankfurt's Monday bar is stamped 00:00 Berlin
        # time, which is Sunday 23:00 in UTC, so converting to UTC first moved every European bar back a day.
        when = pd.Timestamp(ts)
        prices = [_finite(row[name]) for name in ("open", "high", "low", "close")]
        if any(price is None for price in prices):
            continue
        volume = _finite(row["volume"]) if "volume" in frame.columns else 0.0
        records.append({
            "t": when.strftime("%Y-%m-%d"),
            "o": prices[0],
            "h": prices[1],
            "l": prices[2],
            "c": prices[3],
            "v": 0.0 if volume is None else volume,
        })
        p24 = _finite(row["p24"]) if "p24" in frame.columns else None
        if p24:                                    # crypto's price 24 hours before this (today's) bar's close
            records[-1]["p24"] = p24
    return records


def frame_from_records(records) -> pd.DataFrame:
    """The stored daily bars, oldest first. Empty when there are not enough to score."""
    if isinstance(records, str):
        try:
            records = json.loads(records)
        except json.JSONDecodeError:
            return pd.DataFrame()
    if not isinstance(records, list):
        return pd.DataFrame()
    rows = []
    index = []
    for item in records:
        if not isinstance(item, dict):
            continue
        prices = [_finite(item.get(name)) for name in ("o", "h", "l", "c")]
        if any(price is None for price in prices):
            continue
        try:
            when = pd.Timestamp(item.get("t"))
        except (TypeError, ValueError):
            continue
        if pd.isna(when):
            continue
        index.append(when)
        volume = _finite(item.get("v"))
        rows.append({
            "open": prices[0],
            "high": prices[1],
            "low": prices[2],
            "close": prices[3],
            "volume": 0.0 if volume is None else volume,
        })
        if _finite(item.get("p24")):
            rows[-1]["p24"] = _finite(item.get("p24"))
    if len(rows) < 15:
        return pd.DataFrame()
    frame = pd.DataFrame(rows, index=pd.DatetimeIndex(index))
    return frame[~frame.index.duplicated(keep="last")].sort_index()


def frame_from_row(row: dict | None) -> pd.DataFrame:
    """Price history saved on one shared asset row."""
    if not isinstance(row, dict):
        return pd.DataFrame()
    return frame_from_records(row.get("prices"))


def row_timestamp(row: dict | None, field: str) -> float | None:
    """When one column on a shared row was written, in seconds."""
    if not isinstance(row, dict):
        return None
    return _stored_at(row.get(field))


def sentiment_refresh_due(stored_at: float | None) -> bool:
    """True when sentiment has never been saved, or the 12-hour window has passed."""
    return stored_at is None or _age_expired(stored_at)


def technical_refresh_due(stored_at: float | None, margin: float = 0) -> bool:
    """True when prices have never been saved, or the 5-minute window has passed. margin: seconds early (the worker)."""
    if stored_at is None:
        return True
    return datetime.now(timezone.utc).timestamp() - stored_at >= TECHNICAL_REFRESH_SECONDS - margin


def price_payload(kind: str, asset_id: str, frame) -> dict | None:
    """The row save_price_frame writes, with the readings worked out from these very bars: for saving several assets
    in one request (save_price_payloads). None when there is nothing to save."""
    records = records_from_frame(frame)
    if len(records) < 15:
        return None
    identity = _canonical_id(kind, asset_id)
    if not identity:
        return None
    now = datetime.now(timezone.utc).isoformat()
    payload = {"asset_key": asset_market_key(kind, identity), "kind": kind, "asset_id": identity,
               "closes": recent_closes([item["c"] for item in records]), "closes_updated_at": now,
               "prices": records, "prices_updated_at": now}
    try:
        import signals_v2
        import stored_readings

        readings = stored_readings.build(frame_from_records(records).tail(max(15, signals_v2.SCORING_BARS)), kind)
        if readings:
            payload["readings"] = readings
    except Exception as exc:
        print(f"Readings not worked out for {identity}: {str(exc)[:160]}")
    return payload


def save_price_payloads(supabase, payloads: list[dict], chunk: int = 12) -> int:
    """Several assets' prices and readings saved in a few requests rather than one each (29 Nov 2026: one write per
    asset every 5 minutes, about 10,000 lines a day in the database's logs). A chunk the database turns down is saved
    asset by asset instead. Returns how many were saved."""
    import stored_readings

    saved = 0
    # Rows saved together must carry the same columns (the database takes the columns from the request as a whole;
    # a row without readings must never blank another's), so they are grouped by the columns they hold.
    groups: dict = {}
    for row in payloads:
        groups.setdefault(tuple(sorted(row)), []).append(row)
    parts = [rows[i:i + chunk] for rows in groups.values() for i in range(0, len(rows), chunk)]
    for part in parts:
        try:
            supabase.table("asset_market").upsert(part, on_conflict="asset_key", returning=MINIMAL).execute()
            done = part
        except Exception:
            done = []
            for row in part:
                try:
                    supabase.table("asset_market").upsert(row, on_conflict="asset_key", returning=MINIMAL).execute()
                    done.append(row)
                except Exception as exc:
                    _warn(exc)
        for row in done:
            if row.get("readings"):
                stored_readings.remember_daily(row["asset_key"], row["readings"])
        saved += len(done)
    return saved


def save_price_frame(supabase, kind: str, asset_id: str, frame, with_readings: bool = False) -> bool:
    """Store daily bars and the sparkline closes. Leaves sentiment and the logo in place. with_readings (the worker):
    also the readings worked out from these very bars (stored_readings.py), in the same write."""
    records = records_from_frame(frame)
    if len(records) < 15:
        return False
    identity = _canonical_id(kind, asset_id)
    if not identity:
        return False
    closes = recent_closes([item["c"] for item in records])
    now = datetime.now(timezone.utc).isoformat()
    payload = {
        "asset_key": asset_market_key(kind, identity),
        "kind": kind,
        "asset_id": identity,
        "closes": closes,
        "closes_updated_at": now,
        "prices": records,
        "prices_updated_at": now,
    }
    if with_readings:
        try:
            import signals_v2
            import stored_readings

            readings = stored_readings.build(frame_from_records(records).tail(max(15, signals_v2.SCORING_BARS)), kind)
            if readings:
                try:
                    supabase.table("asset_market").upsert({**payload, "readings": readings}, on_conflict="asset_key",
                                                          returning=MINIMAL).execute()
                    stored_readings.remember_daily(payload["asset_key"], readings)
                    return True
                except Exception as exc:      # the readings column not added yet (sql/2026-12-01_stored_readings.sql)
                    print(f"Readings not saved for {identity}: {str(exc)[:160]}")
        except Exception as exc:
            print(f"Readings not worked out for {identity}: {str(exc)[:160]}")
    try:
        supabase.table("asset_market").upsert(payload, on_conflict="asset_key", returning=MINIMAL).execute()
    except Exception as exc:
        _warn(exc)
        if "prices" in str(exc).lower():
            save_price_paths(supabase, [{"kind": kind, "asset_id": identity, "closes": closes}])
        return False
    return True


def save_price_paths(supabase, rows: list[dict]) -> None:
    """Store the recent closes for each asset. Leaves a saved sentiment score in place."""
    now = datetime.now(timezone.utc).isoformat()
    payload = {}
    for row in rows:
        closes = recent_closes(row.get("closes") or [])
        if len(closes) < 2:
            continue
        kind = row.get("kind") or "Crypto"
        asset_id = _canonical_id(kind, row.get("asset_id") or "")
        if not asset_id:
            continue
        key = asset_market_key(kind, asset_id)
        payload[key] = {
            "asset_key": key,
            "kind": kind,
            "asset_id": asset_id,
            "closes": closes,
            "closes_updated_at": now,
        }
    if not payload:
        return
    payload = list(payload.values())
    try:
        supabase.table("asset_market").upsert(payload, on_conflict="asset_key", returning=MINIMAL).execute()
    except Exception as exc:
        _warn(exc)


def save_logos(supabase, rows: list[dict]) -> None:
    """Store one logo address per asset. Leaves prices and sentiment in place."""
    payload = {}
    for row in rows:
        url = str(row.get("logo_url") or "").strip()
        if not url.startswith("https://"):
            continue
        kind = row.get("kind") or "Crypto"
        asset_id = _canonical_id(kind, row.get("asset_id") or "")
        if not asset_id:
            continue
        key = asset_market_key(kind, asset_id)
        payload[key] = {
            "asset_key": key,
            "kind": kind,
            "asset_id": asset_id,
            "logo_url": url,
        }
    if not payload:
        return
    try:
        supabase.table("asset_market").upsert(list(payload.values()), on_conflict="asset_key", returning=MINIMAL).execute()
    except Exception as exc:
        _warn(exc)


def asset_logo(url, label: str, size: int = 22) -> str:
    """Round logo. A letter shows until the picture loads, and if it never does."""
    size = min(48, max(16, int(size)))
    font = max(11, round(size * 0.46))
    letter = next((ch.upper() for ch in str(label or "") if ch.isalnum()), "•")
    mark = (
        f"<span style='width:{size}px;height:{size}px;border-radius:999px;background:#eef2ff;"
        f"color:#3730a3;font-size:{font}px;font-weight:700;display:inline-flex;"
        "align-items:center;justify-content:center;flex:none;overflow:hidden;'>"
        f"{html.escape(letter)}</span>"
    )
    cleaned = str(url or "").strip() if isinstance(url, str) else ""
    if (
        not cleaned.startswith("https://")
        or len(cleaned) > 500
        or any(mark_char in cleaned for mark_char in (" ", '"', "'", "<", ">", "\\"))
    ):
        return mark
    safe = html.escape(cleaned, quote=True)
    return (
        f"<span style='position:relative;width:{size}px;height:{size}px;flex:none;display:inline-flex;'>"
        f"{mark}"
        f"<img src='{safe}' alt='' width='{size}' height='{size}' "
        f"style='position:absolute;inset:0;width:{size}px;height:{size}px;border-radius:999px;"
        "object-fit:cover;background:#ffffff;' onerror='this.remove()'>"
        "</span>"
    )


def heading_with_logo(text: str, url, label: str) -> str:
    """A section title with the asset logo at the same height as the heading."""
    safe = html.escape(text)
    logo = asset_logo(url, label or text, size=32)
    return (
        "<div style='display:flex;align-items:center;gap:12px;margin:0.2rem 0 0.4rem;'>"
        f"{logo}<h3 style='margin:0;padding:0;line-height:1.2;font-size:1.5rem;font-weight:600;'>"
        f"{safe}</h3></div>"
    )


def load_market_moods(supabase) -> dict[str, dict] | None:
    """The crypto and stock sentiment rows. None when the table is not there yet."""
    try:
        response = (
            supabase.table("market_mood")
            .select("market_key, query, sentiment_report, sentiment_updated_at")
            .execute()
        )
    except Exception as exc:
        _warn(exc)
        return None
    return {
        str(row.get("market_key")): row
        for row in (response.data or [])
        if row.get("market_key")
    }


def save_market_mood(supabase, market_key: str, query: str, report: dict, stored_at: float) -> bool:
    """Store one whole-market score so every account can show it."""
    if market_key not in ("crypto", "stock") or not isinstance(report, dict) or not report.get("ok"):
        return False
    try:
        score = float(report.get("score"))
    except (TypeError, ValueError):
        return False
    if score != score:
        return False
    payload = {
        "market_key": market_key,
        "query": query,
        "sentiment_score": score,
        "sentiment_report": report,
        "sentiment_updated_at": datetime.fromtimestamp(stored_at, timezone.utc).isoformat(),
    }
    try:
        supabase.table("market_mood").upsert(payload, on_conflict="market_key", returning=MINIMAL).execute()
    except Exception as exc:
        _warn(exc)
        return False
    _record_sentiment_history(supabase, market_key, score, stored_at, report)
    return True


def save_sentiment(supabase, kind: str, asset_id: str, report: dict, stored_at: float) -> None:
    """Store one headline score so every account can show it."""
    if not isinstance(report, dict) or not report.get("ok"):
        return
    try:
        score = float(report.get("score"))
    except (TypeError, ValueError):
        return
    if score != score:
        return
    identity = _canonical_id(kind, asset_id)
    if not identity:
        return
    payload = {
        "asset_key": asset_market_key(kind, identity),
        "kind": kind,
        "asset_id": identity,
        "sentiment_score": score,
        "sentiment_report": report,
        "sentiment_updated_at": datetime.fromtimestamp(stored_at, timezone.utc).isoformat(),
    }
    try:
        supabase.table("asset_market").upsert(payload, on_conflict="asset_key", returning=MINIMAL).execute()
    except Exception as exc:
        _warn(exc)
        return
    _record_sentiment_history(supabase, asset_market_key(kind, identity), score, stored_at, report)
    drop_expired_sentiment_comments(supabase)


HISTORY_ARTICLES_MAX = 30


def history_payload(subject_key: str, score: float, stored_at: float, report: dict | None = None) -> dict:
    """Arguments for record_sentiment_score: one observation with its model, coverage and the articles
    it rests on (id, title, source, link, publication time, score, note). The database keeps each
    article once (by id) and the observation keeps only the ids and scores."""
    payload = {
        "subject_key": subject_key,
        "score": score,
        "recorded_at": datetime.fromtimestamp(stored_at, timezone.utc).isoformat(),
    }
    if not isinstance(report, dict):
        return payload
    cover = report.get("coverage") if isinstance(report.get("coverage"), dict) else {}
    articles = []
    for row in report.get("headlines") or []:
        if not isinstance(row, dict) or not row.get("id"):
            continue
        articles.append({key: row.get(key) for key in ("id", "title", "source", "link", "published_at", "score", "note")
                         if row.get(key) is not None})
        if len(articles) >= HISTORY_ARTICLES_MAX:
            break
    payload.update({
        "model": str(report.get("model") or "")[:60] or None,
        "coverage": cover.get("level"),
        "events": cover.get("events"),
        "sources": cover.get("sources"),
        "articles": articles or None,
    })
    return payload


def _record_sentiment_history(supabase, subject_key: str, score: float, stored_at: float, report: dict | None = None) -> None:
    """Append one observation. A repeat of the same update is ignored by the database (same subject and
    time). Until the history columns from supabase_rls.sql are added, only the score and time are kept."""
    if not subject_key:
        return
    payload = history_payload(subject_key, score, stored_at, report)
    try:
        supabase.rpc("record_sentiment_score", payload).execute()
        return
    except Exception as exc:
        if len(payload) == 3:
            print(f"Sentiment history was not stored for {subject_key}: {exc}")
            return
        print(f"Sentiment history for {subject_key} stored without model and articles "
              f"(run sql/2026-11-03_sentiment_history.sql): {str(exc)[:120]}")
    try:
        supabase.rpc("record_sentiment_score", {k: payload[k] for k in ("subject_key", "score", "recorded_at")}).execute()
    except Exception as exc:
        print(f"Sentiment history was not stored for {subject_key}: {exc}")


def load_market_columns(supabase, keys: list[str], columns: str) -> dict[str, dict]:
    """Only the named columns of these assets' rows (always with asset_key): for checks such as "is this due?",
    which must not download whole price histories. Empty when the table or a column is missing."""
    wanted = [key for key in keys if key]
    if not wanted:
        return {}
    try:
        rows = (supabase.table("asset_market").select(f"asset_key, {columns}").in_("asset_key", wanted)
                .execute().data or [])
    except Exception as exc:
        _warn(exc)
        return {}
    return {row["asset_key"]: row for row in rows if row.get("asset_key")}


# The app server keeps the shared rows it has read (the same for every account) and, on each load, first asks only
# for the rows' save times; whole rows (price history, sentiment report) are downloaded again only when one of
# those times changed. Pages redraw far more often than the data changes, and each full row is tens of KB of the
# database's monthly egress allowance. Switched on by the app only (enable_row_cache), so the worker and tests read
# directly.
_STAMPS = "prices_updated_at, sentiment_updated_at, closes_updated_at, market_stats_updated_at, earnings_checked_at"
_ROW_CACHE: dict | None = None
_ROW_CACHE_MAX_AGE = 1800        # and every half hour anyway, for columns without a save time (the logo)


def enable_row_cache() -> None:
    global _ROW_CACHE
    if _ROW_CACHE is None:
        _ROW_CACHE = {}


def load_shared_market(supabase, keys: list[str]) -> dict[str, dict]:
    """Rows already stored for these assets. Empty when the table is not there yet."""
    wanted = [key for key in keys if key]
    if not wanted:
        return {}
    if _ROW_CACHE is None:
        return _load_rows(supabase, wanted)
    try:
        stamps = {row["asset_key"]: tuple(row.get(c.strip()) for c in _STAMPS.split(","))
                  for row in (supabase.table("asset_market").select(f"asset_key, {_STAMPS}")
                              .in_("asset_key", wanted).execute().data or []) if row.get("asset_key")}
    except Exception:                      # an older table without every time column: read whole rows
        return _load_rows(supabase, wanted)
    now = time.time()
    stale = [k for k in stamps if k not in _ROW_CACHE or _ROW_CACHE[k][0] != stamps[k]
             or now - _ROW_CACHE[k][2] > _ROW_CACHE_MAX_AGE]
    if stale:
        # A row this server already holds is brought up to date without its price history: every other column,
        # plus only the newest few bars, spliced onto the history it has (17 Nov 2026: whole histories, re-read
        # after each price refresh and every half hour, were most of the database's data out). A whole row is
        # read when it is new here, every few hours, or when the newest bars don't join on.
        whole = [k for k in stale if not _ROW_CACHE.get(k) or not isinstance(_ROW_CACHE[k][1].get("prices"), list)
                 or now - _FULL_AT.get(k, 0.0) > _FULL_EVERY_SECONDS
                 or price_basis.old(k, _ROW_CACHE[k][0][0])]          # never join new share prices to old ones
        light = [k for k in stale if k not in whole]
        prices_for = {k: _ROW_CACHE[k][1].get("prices") for k in light}
        moved = [k for k in light if _ROW_CACHE[k][0][0] != stamps[k][0]]       # its prices were refreshed
        recent = _recent_prices(supabase, moved) if moved else {}
        for k in moved:
            prices_for[k] = _join_recent(prices_for[k], recent.get(k))
            if prices_for[k] is None:                                             # read the whole row instead
                whole.append(k)
        light = [k for k in light if k not in whole]
        fresh = {}
        if light:
            rows = _load_rows(supabase, light, light=True)
            for k in light:
                if k in rows:
                    fresh[k] = {**rows[k], "prices": prices_for[k]}
        if whole:
            full = _load_rows(supabase, whole)
            fresh.update(full)
            for k in full:
                _FULL_AT[k] = now
        for k in stale:
            if k in fresh:
                _ROW_CACHE[k] = (stamps[k], fresh[k], now)
    return {k: dict(_ROW_CACHE[k][1]) for k in wanted if k in stamps and k in _ROW_CACHE}


_FULL_AT: dict[str, float] = {}
_FULL_EVERY_SECONDS = 6 * 3600       # a whole history now and then, so a revised older bar comes through
_RECENT_BARS = 5
_RECENT_DOWN_UNTIL = [0.0]


def _recent_prices(supabase, keys: list[str]) -> dict[str, list] | None:
    """The newest few bars per asset (sql/2026-12-03_recent_prices.sql), or {} when that function isn't installed
    (then whole rows are read, as before)."""
    if not keys or time.time() < _RECENT_DOWN_UNTIL[0]:
        return {}
    try:
        rows = supabase.rpc("asset_recent_prices", {"wanted": keys, "bars": _RECENT_BARS}).execute().data or []
    except Exception:
        _RECENT_DOWN_UNTIL[0] = time.time() + 600
        return {}
    out = {}
    for row in rows:
        recent = row.get("recent")
        if isinstance(recent, str):
            try:
                recent = json.loads(recent)
            except json.JSONDecodeError:
                recent = None
        if isinstance(recent, list):
            out[str(row.get("asset_key"))] = recent
    return out


def _join_recent(held, recent) -> list | None:
    """The held history with its newest bars replaced by `recent`, or None when they don't join on (then the whole
    history is read). The first recent bar must be one the held history already has, so no day goes missing."""
    if not isinstance(held, list) or not isinstance(recent, list) or not recent:
        return None
    days = [str(item.get("t")) for item in recent if isinstance(item, dict) and item.get("t")]
    if len(days) != len(recent):
        return None
    first = days[0]
    held_days = {str(item.get("t")) for item in held if isinstance(item, dict)}
    if first not in held_days:
        return None
    joined = [item for item in held if isinstance(item, dict) and str(item.get("t")) < first] + list(recent)
    return joined[-_PRICE_LIMIT:]


def _load_rows(supabase, wanted: list[str], light: bool = False) -> dict[str, dict]:
    """Whole shared rows; light: every column but the price history."""
    global _COLUMN_TIER, _COLUMN_TIER_SINCE
    tiers = (_SHARED_COLUMNS_STATS + ", readings", _SHARED_COLUMNS_STATS, _SHARED_COLUMNS, _SHARED_COLUMNS_LEGACY)
    if light:
        tiers = tuple(tier.replace(", prices,", ",") for tier in tiers)
    # A fall-back to fewer columns is not for life: one odd error must not hide market caps and
    # earnings dates until the next restart. Try the full set again every few minutes.
    if _COLUMN_TIER and time.time() - _COLUMN_TIER_SINCE > _COLUMN_TIER_RETRY_SECONDS:
        _COLUMN_TIER = 0
    start_tier = _COLUMN_TIER
    response = None
    last_error = None
    for tier in range(_COLUMN_TIER, len(tiers)):
        try:
            response = (
                supabase.table("asset_market")
                .select(tiers[tier])
                .in_("asset_key", wanted)
                .execute()
            )
        except Exception as exc:
            last_error = exc
            text = str(exc).lower()
            if "prices" in text or "market_" in text or "column" in text or "readings" in text:
                continue
            _warn(exc)
            return {}
        if tier and tier != start_tier:
            _COLUMN_TIER_SINCE = time.time()
        _COLUMN_TIER = tier
        break
    if response is None:
        _warn(last_error or RuntimeError("shared market data could not be read"))
        return {}
    return {row["asset_key"]: row for row in (response.data or []) if row.get("asset_key")}


def market_stats_from_rows(shared: dict, max_age_seconds: float = 6 * 3600) -> dict:
    """Saved market caps and ranks, as {"crypto": {id: {...}}, "stock": {...}}. Old ones are left out."""
    now = datetime.now(timezone.utc).timestamp()
    out = {"crypto": {}, "stock": {}}
    for row in (shared or {}).values():
        if not isinstance(row, dict):
            continue
        saved_at = _stored_at(row.get("market_stats_updated_at"))
        if saved_at is None or now - saved_at > max_age_seconds:
            continue
        kind = str(row.get("kind") or "")
        asset_id = str(row.get("asset_id") or "")
        key = str(row.get("asset_key") or "")
        # Keys look like "Crypto|sui". (Older code looked for a colon, so saved caps were never
        # found and every server restart waited on the data providers.)
        for mark in ("|", ":"):
            if not asset_id and mark in key:
                kind_part, _, asset_id = key.partition(mark)
                kind = kind or kind_part
        cap = row.get("market_cap")
        rank = row.get("market_rank")
        bucket = "stock" if kind.lower().startswith("stock") else "crypto"
        out[bucket][_canonical_id("Stock" if bucket == "stock" else "Crypto", asset_id)] = {
            "cap": _finite(cap) if cap is not None else None,
            "rank": int(rank) if isinstance(rank, (int, float)) and rank > 0 else None,
        }
    return out


def _row_identity(row: dict) -> tuple[str, str]:
    """(kind, asset id) for a saved row. The page only reads asset_key ("Stock|TSLA"), so the
    kind and id are taken from it when the row has no separate columns for them."""
    kind = str(row.get("kind") or "")
    asset_id = str(row.get("asset_id") or "")
    key = str(row.get("asset_key") or "")
    for mark in ("|", ":"):
        if (not asset_id or not kind) and mark in key:
            kind_part, _, id_part = key.partition(mark)
            kind = kind or kind_part
            asset_id = asset_id or id_part
    return kind, asset_id


def earnings_from_rows(shared: dict, max_age_seconds: float = 36 * 3600) -> dict[str, str | None]:
    """Saved next-earnings dates for stocks: {TICKER: "YYYY-MM-DD" or None}. None means checked, none known.
    A ticker is left out when it was never checked, or the check is old."""
    now = datetime.now(timezone.utc).timestamp()
    out = {}
    for row in (shared or {}).values():
        if not isinstance(row, dict):
            continue
        kind, asset_id = _row_identity(row)
        if kind.lower() != "stock":
            continue
        checked = _stored_at(row.get("earnings_checked_at"))
        asset_id = asset_id.strip().upper()
        if checked is None or not asset_id or now - checked > max_age_seconds:
            continue
        raw = str(row.get("next_earnings") or "").strip()[:10]
        out[asset_id] = raw or None
    return out


def save_earnings(supabase, found: dict) -> None:
    """Store each stock's next earnings date, and that it was checked. found is {TICKER: date or None}."""
    now = datetime.now(timezone.utc).isoformat()
    payload = {}
    for ticker, when in (found or {}).items():
        asset_id = _canonical_id("Stock", ticker)
        if not asset_id:
            continue
        key = asset_market_key("Stock", asset_id)
        payload[key] = {
            "asset_key": key,
            "kind": "Stock",
            "asset_id": asset_id,
            "next_earnings": when or None,
            "earnings_checked_at": now,
        }
    if not payload:
        return
    try:
        supabase.table("asset_market").upsert(list(payload.values()), on_conflict="asset_key", returning=MINIMAL).execute()
    except Exception as exc:
        _warn(exc)


def save_dividends(supabase, found: dict) -> None:
    """Store each stock's dividend facts (data_fetchers.stock_dividend), and that they were checked."""
    now = datetime.now(timezone.utc).isoformat()
    payload = []
    for ticker, facts in (found or {}).items():
        asset_id = _canonical_id("Stock", ticker)
        if not asset_id or not isinstance(facts, dict):
            continue
        payload.append({"asset_key": asset_market_key("Stock", asset_id), "kind": "Stock", "asset_id": asset_id,
                        "dividend": facts, "dividend_checked_at": now})
    if not payload:
        return
    try:
        supabase.table("asset_market").upsert(payload, on_conflict="asset_key", returning=MINIMAL).execute()
    except Exception as exc:
        _warn(exc)


def earnings_status(rows, now=None) -> dict:
    """A plain summary of the saved earnings dates, for the Admin panel.

    rows are asset_market rows for stocks. Returns counts, the newest and oldest check
    (as seconds ago), and one line per stock. Commodities and currencies are stored as stocks
    but have no reports and are never looked up (market_extras), so they are left out.
    """
    import cf_markets

    now = now if now is not None else datetime.now(timezone.utc).timestamp()
    lines, checked_times = [], []
    with_date = none_known = never = 0
    for row in rows or []:
        if not isinstance(row, dict):
            continue
        ticker = str(row.get("asset_id") or "").strip().upper()
        if not ticker or cf_markets.market_of(ticker) != "equity":
            continue
        checked = _stored_at(row.get("earnings_checked_at"))
        date = str(row.get("next_earnings") or "").strip()[:10] or None
        if checked is None:
            never += 1
            state = "never checked"
        else:
            checked_times.append(checked)
            if date:
                with_date += 1
                state = "date saved"
            else:
                none_known += 1
                state = "no date known"
        lines.append({
            "ticker": ticker,
            "next_earnings": date,
            "state": state,
            "checked_ago": None if checked is None else max(0.0, now - checked),
        })
    lines.sort(key=lambda item: (item["state"] != "never checked", item["ticker"]))
    return {
        "stocks": len(lines),
        "with_date": with_date,
        "none_known": none_known,
        "never_checked": never,
        "newest_check_ago": None if not checked_times else max(0.0, now - max(checked_times)),
        "oldest_check_ago": None if not checked_times else max(0.0, now - min(checked_times)),
        "lines": lines,
    }


def load_earnings_status(supabase) -> dict | None:
    """earnings_status for every stock the app has stored. None when the lookup fails."""
    try:
        result = (
            supabase.table("asset_market")
            .select("asset_id,next_earnings,earnings_checked_at")
            .eq("kind", "Stock")
            .execute()
        )
        return earnings_status(list(result.data or []))
    except Exception as exc:
        _warn(exc)
        return None


def held_report_dates(rows, today=None, slack_days: int = 1) -> list[str]:
    """Past report dates that held until the report, oldest first.

    rows are earnings_history rows. A date whose last_seen_at is well before the date
    was replaced by a later one (the company moved it), so it was never a real report day.
    """
    today = pd.Timestamp(today or datetime.now(timezone.utc)).tz_localize(None).normalize() if (today is None or pd.Timestamp(today).tzinfo) else pd.Timestamp(today).normalize()
    kept = []
    for row in rows or []:
        try:
            day = pd.Timestamp(str(row.get("report_date"))[:10]).normalize()
            seen = pd.Timestamp(str(row.get("last_seen_at"))[:19]).normalize()
        except (TypeError, ValueError):
            continue
        if day >= today:
            continue
        if seen >= day - pd.Timedelta(days=slack_days):
            kept.append(day.strftime("%Y-%m-%d"))
    return sorted(set(kept))


def load_earnings_history(supabase, ticker: str) -> list[dict]:
    """Every stored report date for one stock. Empty when there is none or the lookup fails."""
    symbol = str(ticker or "").strip().upper()
    if not symbol:
        return []
    try:
        result = (
            supabase.table("earnings_history")
            .select("report_date,first_seen_at,last_seen_at")
            .eq("ticker", symbol)
            .order("report_date")
            .execute()
        )
        return list(result.data or [])
    except Exception as exc:
        _warn(exc)
        return []


def save_market_stats(supabase, rows: list[dict]) -> None:
    """Store each asset's market cap and rank. Each row is {kind, asset_id, cap, rank}."""
    now = datetime.now(timezone.utc).isoformat()
    payload = {}
    for row in rows or []:
        kind = row.get("kind") or "Crypto"
        asset_id = _canonical_id(kind, row.get("asset_id") or "")
        cap = _finite(row.get("cap")) if row.get("cap") is not None else None
        rank = row.get("rank")
        rank = rank if isinstance(rank, int) and not isinstance(rank, bool) and rank > 0 else None
        if not asset_id or (cap is None and rank is None):
            continue
        key = asset_market_key(kind, asset_id)
        payload[key] = {
            "asset_key": key,
            "kind": kind,
            "asset_id": asset_id,
            "market_cap": cap,
            "market_rank": rank,
            "market_stats_updated_at": now,
        }
    if not payload:
        return
    try:
        supabase.table("asset_market").upsert(list(payload.values()), on_conflict="asset_key", returning=MINIMAL).execute()
    except Exception as exc:
        _warn(exc)


def _stored_at(value) -> float | None:
    raw = str(value or "").strip()
    if not raw:
        return None
    try:
        when = datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except ValueError:
        return None
    if when.tzinfo is None:
        when = when.replace(tzinfo=timezone.utc)
    return when.timestamp()


def sentiment_from_row(row: dict | None) -> tuple[dict | None, float | None]:
    """The last shared headline report, including one waiting on the next update."""
    if not row:
        return None, None
    stored_at = _stored_at(row.get("sentiment_updated_at"))
    if stored_at is None:
        return None, None
    report = row.get("sentiment_report")
    if isinstance(report, str):
        try:
            report = json.loads(report)
        except json.JSONDecodeError:
            return None, None
    if not isinstance(report, dict) or not report.get("ok"):
        return None, None
    return report, stored_at


def _age_expired(stored_at: float) -> bool:
    return datetime.now(timezone.utc).timestamp() - stored_at >= SENTIMENT_REFRESH_SECONDS


# ------------------------------------------------------------------ ✏️ chart drawings (sql/2026-11-27_chart_drawings.sql)

def drawing_key(kind: str, asset_id: str) -> str:
    """The asset a drawing belongs to: "crypto:bitcoin", "equity:AAPL" (every candle size shares it)."""
    k = "crypto" if str(kind).lower() in ("crypto", "coin") else "equity"
    a = str(asset_id or "").strip()
    return f"{k}:{a.lower() if k == 'crypto' else a.upper()}"


def load_drawings(supabase, user_id, asset_key: str) -> tuple[list, str]:
    """(items, updated_at) of this account's drawings on one asset; ([], "") when none or the table is missing."""
    try:
        rows = (supabase.table("chart_drawings").select("items, updated_at").eq("user_id", str(user_id))
                .eq("asset_key", asset_key).limit(1).execute().data or [])
    except Exception:
        return [], ""
    if not rows:
        return [], ""
    items = rows[0].get("items")
    return (items if isinstance(items, list) else []), str(rows[0].get("updated_at") or "")


def save_drawings(supabase, user_id, asset_key: str, items: list) -> None:
    supabase.table("chart_drawings").upsert(
        {"user_id": str(user_id), "asset_key": asset_key, "items": list(items or [])[:400],
         "updated_at": datetime.now(timezone.utc).isoformat()},
        on_conflict="user_id,asset_key").execute()


def share_chart(supabase, asset_key: str, asset_name: str, timeframe: str, items: list, note: str,
                group_ids: list[int]) -> int:
    """Share drawings with communities (their members get a notification). Returns the share's id."""
    res = supabase.rpc("share_chart", {"p_asset_key": asset_key, "p_asset_name": asset_name[:80],
                                       "p_timeframe": timeframe[:8], "p_items": list(items or [])[:400],
                                       "p_note": " ".join(str(note or "").split())[:160],
                                       "p_groups": [int(g) for g in group_ids]}).execute()
    return int(res.data) if res.data is not None else 0


def load_chart_share(supabase, share_id: int) -> dict | None:
    """One shared chart (members of its communities can read it), with who shared it; None when gone."""
    try:
        rows = (supabase.table("chart_shares").select("id, owner_id, asset_key, asset_name, timeframe, items, note")
                .eq("id", int(share_id)).limit(1).execute().data or [])
    except Exception:
        return None
    return rows[0] if rows else None
