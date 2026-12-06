-- 🧪 eToro demo trading lab (6 Dec 2026, Angus: "a write API connection to the eToro test portfolio, to learn how
-- to do this and test the set-ups we will need later"). Safe to run more than once. Adds two tables and three
-- functions; changes nothing else.
--
-- The key is an eToro Demo key with Write permission. Like the Trade Log's read keys it never sits in a table: it
-- goes into Supabase Vault (encrypted by Supabase) and the row keeps only the Vault secret's id. Only the data
-- service (the service role) can read it back, and it only ever sends it to eToro's demo endpoints.
--
-- Saving or removing the key needs a sign-in that passed two-step (the sign-in's aal claim is aal2), and during the
-- beta an admin account. Every action the lab sends to eToro is recorded in demo_trade_actions (what was sent,
-- eToro's answer, the order and position ids), written by the data service; the member reads their own.

create table if not exists public.demo_trade_keys (
    user_id uuid primary key references auth.users (id) on delete cascade,
    secret_id uuid not null,
    label text not null default '' check (char_length(label) <= 60),
    created_at timestamptz not null default now(),
    last_used_at timestamptz,
    last_error text not null default '' check (char_length(last_error) <= 300)
);

alter table public.demo_trade_keys enable row level security;

drop policy if exists "own demo key row" on public.demo_trade_keys;
create policy "own demo key row" on public.demo_trade_keys
    for select
    to authenticated
    using (auth.uid() = user_id);

revoke all on public.demo_trade_keys from public, anon;
grant select on public.demo_trade_keys to authenticated;


create table if not exists public.demo_trade_actions (
    id bigint generated always as identity primary key,
    user_id uuid not null references auth.users (id) on delete cascade,
    at timestamptz not null default now(),
    action text not null check (action in ('open', 'close', 'edit', 'cancel', 'lookup', 'check')),
    request_id uuid,
    instrument_id bigint,
    symbol text not null default '' check (char_length(symbol) <= 40),
    sent jsonb not null default '{}'::jsonb,          -- what was sent (never a key)
    status int,                                        -- eToro's HTTP status
    reply jsonb not null default '{}'::jsonb,          -- eToro's answer (trimmed)
    order_id bigint,
    position_id bigint,
    note text not null default '' check (char_length(note) <= 300)
);

create index if not exists demo_trade_actions_user on public.demo_trade_actions (user_id, at desc);

alter table public.demo_trade_actions enable row level security;

drop policy if exists "own demo actions" on public.demo_trade_actions;
create policy "own demo actions" on public.demo_trade_actions
    for select
    to authenticated
    using (auth.uid() = user_id);

revoke all on public.demo_trade_actions from public, anon;
grant select on public.demo_trade_actions to authenticated;


-- Save (or replace) the member's demo key: two-step sign-in and, during the beta, an admin.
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
                                        created_at = now(), last_used_at = null, last_error = '';
    if old is not null then
        delete from vault.secrets where id = old;
    end if;
    return true;
end;
$$;

revoke all on function public.demo_save_key(jsonb, text) from public, anon;
grant execute on function public.demo_save_key(jsonb, text) to authenticated;


-- Remove the key (and its Vault secret). Two-step sign-in. The action record stays.
create or replace function public.demo_delete_key()
returns boolean
language plpgsql
security definer
set search_path = public, vault
as $$
declare
    sid uuid;
begin
    if coalesce(auth.jwt() ->> 'aal', '') <> 'aal2' then
        raise exception 'two_step';
    end if;
    select secret_id into sid from public.demo_trade_keys where user_id = auth.uid();
    if sid is null then
        return false;
    end if;
    delete from public.demo_trade_keys where user_id = auth.uid();
    delete from vault.secrets where id = sid;
    return true;
end;
$$;

revoke all on function public.demo_delete_key() from public, anon;
grant execute on function public.demo_delete_key() to authenticated;


-- Read a member's key back: the data service only (service role), never a signed-in member.
create or replace function public.demo_key(p_user uuid)
returns jsonb
language plpgsql
security definer
set search_path = public, vault
as $$
declare
    body text;
begin
    select s.decrypted_secret into body
      from public.demo_trade_keys k
      join vault.decrypted_secrets s on s.id = k.secret_id
     where k.user_id = p_user;
    return case when body is null then null else body::jsonb end;
end;
$$;

revoke all on function public.demo_key(uuid) from public, anon, authenticated;
grant execute on function public.demo_key(uuid) to service_role;
