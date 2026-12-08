-- 🪪 The member card (9 Dec 2026): tap a photo in Social to see who someone is. Safe to run more than once.
--
-- profiles.country: an optional two-letter country the member chooses in Settings → Profile (never worked out from
-- their connection). member_card(p_id) returns what the card shows, honouring the member's own choices, kept in
-- user_preferences.settings: card_country, card_recent, card_markets (all shown unless set to false). Counts only,
-- never who: the number of members who have them as a favourite, not their names.

alter table public.profiles add column if not exists country text;
do $$
begin
    if not exists (select 1 from pg_constraint where conname = 'profiles_country_code') then
        alter table public.profiles add constraint profiles_country_code check (country is null or country ~ '^[A-Z]{2}$');
    end if;
end $$;

create or replace function public.member_card(p_id uuid)
returns jsonb
language plpgsql
stable
security definer
set search_path = public
as $$
declare
    me uuid := auth.uid();
    s jsonb := public.chat_settings(p_id);
    p_name text; p_bio text; p_avatar text; p_country text; p_score integer;
begin
    if me is null or p_id is null then
        return null;
    end if;
    select display_name, bio, avatar_url, country, coalesce(social_score, 0)
      into p_name, p_bio, p_avatar, p_country, p_score from public.profiles where user_id = p_id;
    return jsonb_build_object(
        'id', p_id,
        'name', p_name,
        'bio', p_bio,
        'avatar_url', p_avatar,
        'social_score', coalesce(p_score, 0),
        'member_since', (select created_at from auth.users where id = p_id),
        'active_days', (select active_days from public.user_activity where user_id = p_id),
        'posts', (select count(*) from public.chat_messages where user_id = p_id and audience = 'public')
               + (select count(*) from public.sentiment_comments where user_id = p_id)
               + (select count(*) from public.sentiment_replies where user_id = p_id),
        'likes', (select count(*) from public.chat_votes v join public.chat_messages m on m.id = v.message_id
                  where m.user_id = p_id and v.vote = 1 and v.user_id <> p_id)
               + (select count(*) from public.sentiment_comment_votes v join public.sentiment_comments c on c.id = v.comment_id
                  where c.user_id = p_id and v.vote = 1 and v.user_id <> p_id)
               + (select count(*) from public.sentiment_reply_votes v join public.sentiment_replies r on r.id = v.reply_id
                  where r.user_id = p_id and v.vote = 1 and v.user_id <> p_id),
        'favourited_by', (select count(*) from public.user_preferences
                          where user_id <> p_id and coalesce(settings -> 'favourites', '[]'::jsonb) ? p_id::text),
        'can_message', p_id <> me and public.chat_may_message(me, p_id),
        'country', case when coalesce((s ->> 'card_country')::boolean, true) then p_country end,
        'markets', case when coalesce((s ->> 'card_markets')::boolean, true) then
                       case when coalesce((s ->> 'trade_crypto')::boolean, true) and coalesce((s ->> 'trade_equities')::boolean, true) then 'both'
                            when coalesce((s ->> 'trade_crypto')::boolean, true) then 'crypto' else 'equity' end end,
        'recent', case when coalesce((s ->> 'card_recent')::boolean, true) then (
            select coalesce(jsonb_agg(x order by x.created_at desc), '[]'::jsonb) from (
                select body, created_at from (
                    select body, created_at from public.chat_messages where user_id = p_id and audience = 'public'
                    union all
                    select body, created_at from public.sentiment_comments where user_id = p_id
                    union all
                    select body, created_at from public.sentiment_replies where user_id = p_id
                ) everything order by created_at desc limit 3
            ) x) else '[]'::jsonb end
    );
end;
$$;

revoke all on function public.member_card(uuid) from public, anon;
grant execute on function public.member_card(uuid) to authenticated;
