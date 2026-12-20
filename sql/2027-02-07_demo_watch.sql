-- 🎫 Trade notifications for the eToro demo (Angus, 21 Dec 2026): what the data service saw on the member's demo
-- account last time (service/demo_watch.py), so it can tell them when an order fills or a position closes. Written
-- by the service only; the member's own row is already readable by them (sql/2027-01-07_demo_trading.sql), and the
-- grants there cover only select. Safe to run more than once.

alter table public.demo_trade_keys add column if not exists watch jsonb;
alter table public.demo_trade_keys add column if not exists watch_at timestamptz;

-- A new key may be for another demo account: start the comparison afresh (security review, 21 Dec 2026), so the old
-- account's positions don't all read as "closed".
create or replace function public.demo_save_key(p_keys jsonb, p_label text default '')
returns boolean
language plpgsql
security definer
set search_path = public, vault
as $$
declare
    who uuid := auth.uid();
    old uuid;
    sid uuid;
begin
    if who is null then
        raise exception 'sign in first';
    end if;
    if coalesce(auth.jwt() ->> 'aal', '') <> 'aal2' then
        raise exception 'two_step';
    end if;
    if not public.is_admin() then
        raise exception 'admins only during the beta';
    end if;
    if jsonb_typeof(p_keys) <> 'object' or pg_column_size(p_keys) > 4000
       or coalesce(p_keys ->> 'api_key', '') = '' or coalesce(p_keys ->> 'user_key', '') = '' then
        raise exception 'keys must be an object with api_key and user_key';
    end if;
    select secret_id into old from public.demo_trade_keys where user_id = who;
    sid := vault.create_secret(p_keys::text, 'demo_trade_' || who::text || '_' || extract(epoch from now())::bigint,
                               'eToro demo write key (trading lab)');
    insert into public.demo_trade_keys (user_id, secret_id, label)
    values (who, sid, left(coalesce(p_label, ''), 60))
    on conflict (user_id) do update set secret_id = excluded.secret_id, label = excluded.label,
                                        created_at = now(), last_used_at = null, last_error = '',
                                        watch = null, watch_at = null;
    if old is not null then
        delete from vault.secrets where id = old;
    end if;
    return true;
end;
$$;
revoke all on function public.demo_save_key(jsonb, text) from public, anon;
grant execute on function public.demo_save_key(jsonb, text) to authenticated;
