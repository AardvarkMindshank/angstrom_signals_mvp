"""The two emails a beta applicant can get: a seat, or a polite no. Used by the dashboard and the alert worker."""
from __future__ import annotations

import html

from email_brand import render_email


def _first_name(name: str) -> str:
    words = " ".join(str(name or "").split()).split(" ")
    return html.escape(words[0]) if words and words[0] else "there"


# Three things to try in the first ten minutes (8 Dec 2026): testers who try these come back.
FIRST_STEPS = ("<strong>Three things to try in your first ten minutes:</strong><br>"
               "1. Search for the coins and stocks you trade and add them to your watchlist.<br>"
               "2. Open Snapshot and read (or play) today's Passage Plan and Morning Outlook.<br>"
               "3. In the Journal, connect your exchange (read-only) or log a recent trade, and see what it says about you.")


def welcome_email(name: str, app_url: str, nda: bool | None = None, link: str = "") -> tuple[str, str, str]:
    """(subject, html, plain text) for an applicant who got a seat. With link (their own one-time sign-in link from
    the worker), the button sets their password and takes them straight in; without it, the button opens the app.
    When the beta NDA is switched on, the email says it is signed at the first sign-in."""
    if nda is None:
        try:
            import nda as nda_module

            current = nda_module.current()
            nda = bool(current and current["enforce"])
        except Exception:
            nda = False
    if link:
        how = ("Press <strong>Set your password</strong> below: it opens MarketNavi, you choose a password, and you "
               "are in. The button works once, for 24 hours; after that, use <strong>Forgot password?</strong> on "
               "the sign-in page. Or simply choose <strong>Continue with Google</strong> there with this email address.")
    else:
        how = ("Open MarketNavi, then choose <strong>Continue with Google</strong> with this email address, or "
               "<strong>Forgot password?</strong> to set a password for it.")
    extra = (["When you first sign in, you will be asked to read and sign the beta non-disclosure agreement "
              "(a minute, once). You will get a signed copy by email."] if nda else [])
    page, plain = render_email(
        "You are in",
        [f"Hi {_first_name(name)}, thank you for applying. You have a seat in the MarketNavi closed beta.", how]
        + extra + [FIRST_STEPS,
            "It is free for accepted beta traders. Seats are limited, and we would love your honest "
            "feedback: use the Feedback box in the app. If we introduce paid tiers later, we will "
            "give at least 30 days' notice. And as a thank-you: if you stay with us when the beta ends, "
            "you get 50% off your first year on any paid plan.",
        ],
        button=("Set your password", link) if link else ("Open MarketNavi", app_url),
        tone="up",
        preheader="Your seat in the MarketNavi closed beta is ready.",
    )
    return "You are in: MarketNavi closed beta", page, plain


def barred_email(inbox: str = "support@marketnavi.ai") -> tuple[str, str, str]:
    """(subject, html, plain text) for an address an admin has barred."""
    import html

    page, plain = render_email(
        "Your account is barred",
        ["Your MarketNavi account is barred at this time.",
         f'You can email <a href="mailto:{html.escape(inbox, quote=True)}" style="color:#1d5fd1;">{html.escape(inbox)}</a>.'],
        tone="down")
    return "Your MarketNavi account is barred", page, plain


def declined_email(name: str) -> tuple[str, str, str]:
    """(subject, html, plain text) for an applicant we cannot offer a seat to right now."""
    page, plain = render_email(
        "Thank you for applying",
        [
            f"Hi {_first_name(name)}, thank you for applying to the MarketNavi closed beta, and for "
            "taking the time to tell us about your trading.",
            "We have a small number of seats while we build with a handful of experienced traders, and we are "
            "not able to offer you one in this round. That is not a judgement on you or your trading.",
            "You are welcome to apply again later, and we will announce it on marketnavi.ai when more "
            "places open.",
        ],
        tone="info",
        preheader="An update on your MarketNavi beta request.",
    )
    return "Your MarketNavi beta request", page, plain


def nudge_email(name: str, link: str, app_url: str) -> tuple[str, str, str]:
    """(subject, html, plain text) three days after the welcome, for a tester who hasn't signed in yet."""
    page, plain = render_email(
        "Your seat is waiting",
        [f"Hi {_first_name(name)}, your seat in the MarketNavi closed beta is still yours, but you haven't been in yet.",
         "It takes two minutes: set a password (or use Continue with Google with this email address), add a couple of "
         "the assets you trade, and read today's Passage Plan.",
         FIRST_STEPS,
         "If now isn't a good time, just reply and we'll hold your seat or pass it on. No hard feelings."],
        button=("Set your password", link) if link else ("Open MarketNavi", app_url),
        tone="info",
        preheader="Your MarketNavi beta seat is waiting for you.",
    )
    return "Your MarketNavi seat is waiting", page, plain


def checkin_email(name: str, feedback_url: str) -> tuple[str, str, str]:
    """(subject, html, plain text) a week after a tester's first visit: two questions, answered in the app."""
    page, plain = render_email(
        "One week in: two quick questions",
        [f"Hi {_first_name(name)}, you've had MarketNavi for a week. Thank you for being one of our founding testers.",
         "Two questions, a line each is plenty:<br><strong>1. What's one thing that confused you?</strong><br>"
         "<strong>2. What's one thing you'd miss if it disappeared?</strong>",
         "Answer in the app's Feedback box (it goes straight to the people building it), or simply reply to this email. "
         "We read every answer, and the next release notes will show what changed because of them."],
        button=("Open Feedback", feedback_url),
        tone="up",
        preheader="Two quick questions about your first week.",
    )
    return "One week in: two quick questions", page, plain
