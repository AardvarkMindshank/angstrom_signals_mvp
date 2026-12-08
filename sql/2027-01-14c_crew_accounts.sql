-- ⚓ Let the crew's accounts through the beta gate (8 Dec 2026). Safe to run more than once.
--
-- During the closed beta an account can only be made for an approved email (beta_access). The crew's accounts
-- (crew_posts.py) use the owner's own sub-addresses, angus+crew-<name>@marketnavi.ai, so those are let through too;
-- anyone else trying one would need the confirmation email, which only reaches the owner's inbox.
create or replace function public.beta_gate()
returns trigger
language plpgsql
security definer
set search_path = public
as $$
begin
    if public.signup_is_open() then
        return new;
    end if;
    if exists (
        select 1 from public.beta_access
        where email = lower(btrim(coalesce(new.email, '')))
    ) then
        return new;
    end if;
    if lower(coalesce(new.email, '')) ~ '^angus\+crew-[a-z]+@marketnavi\.ai$' then
        return new;                                -- a crew account
    end if;
    raise exception 'MarketNavi is in closed beta. Request access at marketnavi.ai/beta.html.';
end;
$$;
