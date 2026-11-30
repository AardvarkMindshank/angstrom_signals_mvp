-- 📢 Breaking-news specials (30 Nov 2026): each draft bulletin gets its video, made automatically and sent to the admin
-- to check. Publishing the bulletin then posts the video to the social channels. Safe to run more than once.
--
-- video_status: (empty) not made yet · making · ready · failed · remake (an admin edited the words and asked for a new one)

alter table public.bulletins add column if not exists video_status text;
alter table public.bulletins add column if not exists video_at timestamptz;
alter table public.bulletins add column if not exists video_seconds numeric;

-- Admins may ask for the video to be made again after tidying the words.
grant update (status, decided_at, decided_by, title, summary, readings, video_status) on public.bulletins to authenticated;
