-- 💬 The chat's whole history, a page at a time, and a search (8 Dec 2026). Safe to run more than once.
--
-- The chat showed the newest 60 conversations and nothing older, though every message is kept. chat_feed_page is
-- the same feed, 60 conversations at a time: p_before gives the ones before a time (the app loads them as you scroll
-- back), and p_search only the conversations where a message contains the words typed (2+ characters), searched
-- across the whole history. Same privacy rules as chat_feed: only what the member may read, minus people they
-- blocked. At today's size a plain search is quick; if the chat reaches hundreds of thousands of messages, add a
-- trigram index on body.

create index if not exists chat_messages_root_time on public.chat_messages (created_at desc) where parent_id is null;

create or replace function public.chat_feed_page(p_before timestamptz default null, p_search text default null)
returns table (
    id bigint,
    parent_id bigint,
    author_name text,
    avatar_url text,
    body text,
    created_at timestamptz,
    mine boolean,
    thumbs_up integer,
    thumbs_down integer,
    my_vote smallint,
    author_id uuid,
    social_score integer,
    audience text,
    group_id bigint,
    group_name text,
    recipient_id uuid,
    recipient_name text
)
language sql
stable
security definer
set search_path = public
as $$
    with me as (
        select auth.uid() as uid, coalesce(public.chat_settings(auth.uid()) -> 'blocked', '[]'::jsonb) as blocked
    ),
    visible as (
        select chat_messages.*
        from public.chat_messages, me
        where public.chat_can_read(chat_messages.audience, chat_messages.user_id, chat_messages.group_id,
                                   chat_messages.recipient_id, me.uid)
          and not (me.blocked ? chat_messages.user_id::text)
    ),
    find as (
        select '%' || replace(replace(replace(btrim(p_search), '\', '\\'), '%', '\%'), '_', '\_') || '%' as pattern
        where char_length(btrim(coalesce(p_search, ''))) >= 2
    ),
    roots as (
        select visible.id
        from visible
        where visible.parent_id is null
          and (p_before is null or visible.created_at < p_before)
          and (not exists (select 1 from find)
               or visible.body ilike (select pattern from find)
               or exists (select 1 from visible as answers
                          where answers.parent_id = visible.id and answers.body ilike (select pattern from find)))
        order by visible.created_at desc
        limit 60
    )
    select
        messages.id,
        messages.parent_id,
        coalesce(
            nullif(btrim(profiles.display_name), ''),
            nullif(split_part(users.email, '@', 1), ''),
            'Member'
        ),
        profiles.avatar_url,
        messages.body,
        messages.created_at,
        messages.user_id = auth.uid(),
        (
            select count(*)::integer
            from public.chat_votes as votes
            where votes.message_id = messages.id
              and votes.vote = 1
        ),
        (
            select count(*)::integer
            from public.chat_votes as votes
            where votes.message_id = messages.id
              and votes.vote = -1
        ),
        (
            select votes.vote
            from public.chat_votes as votes
            where votes.message_id = messages.id
              and votes.user_id = auth.uid()
        ),
        messages.user_id,
        coalesce(profiles.social_score, 0),
        messages.audience,
        messages.group_id,
        groups.name,
        messages.recipient_id,
        coalesce(
            nullif(btrim(recipient_profiles.display_name), ''),
            nullif(split_part(recipients.email, '@', 1), ''),
            case when messages.recipient_id is null then null else 'Member' end
        )
    from visible as messages
    left join public.profiles as profiles
      on profiles.user_id = messages.user_id
    left join auth.users as users
      on users.id = messages.user_id
    left join public.user_groups as groups
      on groups.id = messages.group_id
    left join public.profiles as recipient_profiles
      on recipient_profiles.user_id = messages.recipient_id
    left join auth.users as recipients
      on recipients.id = messages.recipient_id
    where messages.id in (select roots.id from roots)
       or messages.parent_id in (select roots.id from roots);
$$;
revoke all on function public.chat_feed_page(timestamptz, text) from public, anon;
grant execute on function public.chat_feed_page(timestamptz, text) to authenticated;
