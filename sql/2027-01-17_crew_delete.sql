-- ⚓ Admins delete a crew post where they see it (8 Dec 2026). Safe to run more than once.
-- p_kind: 'chat' (a chat message and its replies), 'comment' (a comment and its replies) or 'reply' (a reply under
-- a comment). Only for posts by a crew account (app_settings "crew"), and only by an admin; anything else is refused
-- with an error the app shows.
create or replace function public.admin_delete_crew_post(p_kind text, p_id bigint)
returns void
language plpgsql
security definer
set search_path = public
as $$
declare
    author uuid;
begin
    if not public.is_admin() then
        raise exception 'Only an admin can delete crew posts.';
    end if;
    if p_kind = 'chat' then
        select user_id into author from public.chat_messages where id = p_id;
    elsif p_kind = 'reply' then
        select user_id into author from public.sentiment_replies where id = p_id;
    elsif p_kind = 'comment' then
        select user_id into author from public.sentiment_comments where id = p_id;
    else
        raise exception 'Unknown kind of post.';
    end if;
    if author is null then
        return;                                    -- already gone
    end if;
    if not exists (select 1 from public.app_settings s, jsonb_each(coalesce(s.value, '{}'::jsonb)) e
                   where s.key = 'crew' and e.value ->> 'id' = author::text) then
        raise exception 'That post is not by the crew.';
    end if;
    if p_kind = 'chat' then
        delete from public.chat_messages where parent_id = p_id;
        delete from public.chat_messages where id = p_id;
    elsif p_kind = 'reply' then
        delete from public.sentiment_replies where id = p_id;
    else
        delete from public.sentiment_replies where comment_id = p_id;
        delete from public.sentiment_comments where id = p_id;
    end if;
    update public.crew_posts set status = 'removed' where target_id = p_id
        and kind = case when p_kind = 'chat' then 'chat' when p_kind = 'comment' then 'comment' else 'reply' end;
end;
$$;
revoke all on function public.admin_delete_crew_post(text, bigint) from public, anon;
grant execute on function public.admin_delete_crew_post(text, bigint) to authenticated;
