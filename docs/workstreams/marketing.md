# Workstream 5: Marketing

Owns: training and marketing videos, socials (YouTube working; Facebook/Instagram parked, via Make.com when ready;
TikTok app in review), the George story series ("The Day George Came Aboard"), the 90-second ad, website copy and
pricing pages.

Positioning (agreed): MarketNavi first (read the market, your own rules, continual learning), George a key feature but
not the whole story. Order: understand and read the market; a personal AI assistant guiding entries and exits step by
step; build and test your own rules and see George's engine; you learn, George learns, every week. George (advice
add-on) and George⁺ (Elite, can trade within limits, never withdraw). Prices live: Free $0, Plus $15, Pro $39,
Elite $89; founding members 50% off the first year; the George add-on price and Elite at $129 are undecided.

Rules: show the exact input picture before any paid AI generation run; publishing needs Angus's yes; memory files
"marketnavi-videos", "marketnavi-positioning" and "marketnavi-crew" hold the decisions so far.

## Every release (Angus, 20 Dec 2026: "so that it gets done every time we have a new release")
1. Write the notes in releases/releases.json (12 languages) and get Angus's yes on the English.
2. In the same entry: `image` (a picture for Telegram, X, Facebook and Threads, kept in releases/), `social.x` (X fits
   in 280), `social.stills` (the phone stills to take: `markets`, `map:SETKEY`, `canvas/radar`, any page address) and
   `social.carousel` (one per highlight: `still:TOP-BOTTOM` crops in the phone's 844 points, `+` to stack two,
   `logo`, or blank for words only). Try the stills first with the release-stills workflow and check the slides.
   tests/test_release_post.py fails a release without them.
3. After it is merged and deployed, with Angus's yes to post: run the Social post workflow with `release` = the version.
   That one run takes the stills, makes the 1080x1350 carousel (video/carousel.py), puts the release pack on the
   website (marketnavi.ai/release-pack.html?v=VERSION: the picture and slides to save to Photos, and a Copy button per
   post), posts Telegram and X with the picture, and emails Angus the pack link for Facebook, Instagram, Threads and
   YouTube. Hashtags as the daily video: Facebook, Instagram and YouTube only. To resend only the email: `only` = email.
