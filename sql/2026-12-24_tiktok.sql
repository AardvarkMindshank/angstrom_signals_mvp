-- MarketNavi's own TikTok account, for posting the daily video from Admin › TikTok (29 Nov 2026). Safe to run more
-- than once.
--
-- The TikTok sign-in tokens are kept encrypted in Supabase Vault, never in a table. Only an admin can save, read or
-- forget them, through these three functions (the data service calls them with the admin's own sign-in):
--   tiktok_save(p_tokens)  keep the tokens (and the account's name and picture, to show who is connected)
--   tiktok_tokens()        read them back (admins only)
--   tiktok_forget()        delete them (Disconnect)

create or replace function public.tiktok_save(p_tokens jsonb)
returns void
language plpgsql
security definer
set search_path = public, vault
as $$
declare
    sid uuid;
begin
    if not coalesce(public.is_admin(), false) then
        raise exception 'not allowed';
    end if;
    if p_tokens is null or jsonb_typeof(p_tokens) <> 'object' or octet_length(p_tokens::text) > 8000 then
        raise exception 'bad tokens';
    end if;
    select id into sid from vault.secrets where name = 'tiktok_marketnavi';
    if sid is null then
        perform vault.create_secret(p_tokens::text, 'tiktok_marketnavi', 'MarketNavi TikTok account (Admin › TikTok)');
    else
        perform vault.update_secret(sid, p_tokens::text);
    end if;
end;
$$;

create or replace function public.tiktok_tokens()
returns jsonb
language plpgsql
security definer
set search_path = public, vault
as $$
begin
    if not coalesce(public.is_admin(), false) then
        raise exception 'not allowed';
    end if;
    return (select decrypted_secret::jsonb from vault.decrypted_secrets where name = 'tiktok_marketnavi' limit 1);
end;
$$;

create or replace function public.tiktok_forget()
returns void
language plpgsql
security definer
set search_path = public, vault
as $$
begin
    if not coalesce(public.is_admin(), false) then
        raise exception 'not allowed';
    end if;
    delete from vault.secrets where name = 'tiktok_marketnavi';
end;
$$;

revoke all on function public.tiktok_save(jsonb) from public, anon;
revoke all on function public.tiktok_tokens() from public, anon;
revoke all on function public.tiktok_forget() from public, anon;
grant execute on function public.tiktok_save(jsonb) to authenticated;
grant execute on function public.tiktok_tokens() to authenticated;
grant execute on function public.tiktok_forget() to authenticated;
