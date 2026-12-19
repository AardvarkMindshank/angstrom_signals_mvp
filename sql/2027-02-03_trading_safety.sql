-- Trading safety (security review, 19 Dec 2026). Safe to run more than once.
-- 1. Trade Log connections: saving a platform key needs a sign-in that passed two-step (the sign-in's aal claim is
--    aal2), as the demo trading key already does. Same function otherwise.
-- 2. Demo lab: the database refuses a second open or close with the same request ID, so an order is never sent twice
--    (the data service also checks first). Only from 20 Dec 2026: earlier rows include the deliberate resend test.

create or replace function public.tradelog_save_connection(p_platform text, p_label text, p_keys jsonb)
returns uuid
language plpgsql
security definer
set search_path = public, vault
as $$
declare
    who uuid := auth.uid();
    sid uuid;
    cid uuid := gen_random_uuid();
begin
    if who is null then
        raise exception 'sign in first';
    end if;
    if coalesce(auth.jwt() ->> 'aal', '') <> 'aal2' then
        raise exception 'needs two-step';
    end if;
    if p_platform not in ('etoro', 'binance', 'coinbase', 'kraken') then
        raise exception 'unknown platform';
    end if;
    if jsonb_typeof(p_keys) <> 'object' or pg_column_size(p_keys) > 4000 then
        raise exception 'keys must be a small object';
    end if;
    if (select count(*) from public.trade_connections where user_id = who) >= 10 then
        raise exception 'too many connections';
    end if;
    sid := vault.create_secret(p_keys::text, 'tradelog_' || cid::text, 'Trade Log read-only broker key');
    insert into public.trade_connections (id, user_id, platform, label, secret_id)
    values (cid, who, p_platform, left(coalesce(p_label, ''), 60), sid);
    return cid;
end;
$$;

revoke all on function public.tradelog_save_connection(text, text, jsonb) from public, anon;
grant execute on function public.tradelog_save_connection(text, text, jsonb) to authenticated;

create unique index if not exists demo_trade_actions_once
    on public.demo_trade_actions (user_id, request_id, action)
    where action in ('open', 'close') and request_id is not null and at >= timestamptz '2026-12-20 00:00:00+00';
