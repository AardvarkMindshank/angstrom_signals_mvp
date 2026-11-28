-- Trade Log: Coinbase and Binance (spot and Convert) beside eToro. Allows the new platform name, and gives each
-- connection a place to keep its exchange fills, so each pass asks the exchange only for what is new. Safe to run more
-- than once.

alter table public.trade_connections drop constraint if exists trade_connections_platform_check;
alter table public.trade_connections add constraint trade_connections_platform_check
    check (platform in ('etoro', 'binance', 'coinbase'));
alter table public.trade_connections add column if not exists spot_fills jsonb;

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
    if p_platform not in ('etoro', 'binance', 'coinbase') then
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
