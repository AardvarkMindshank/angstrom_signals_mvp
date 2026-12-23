-- 🛡️ The one switch that stops every automatic safety-exit move and close on the eToro demo (security review,
-- 23 Dec 2026). Set "off" to true to stop them all at once; members' own setting stays as it is.
insert into public.app_settings (key, value)
values ('trade_auto', '{"off": false}'::jsonb)
on conflict (key) do nothing;
