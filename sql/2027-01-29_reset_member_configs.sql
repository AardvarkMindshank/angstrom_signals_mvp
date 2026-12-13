-- 🧹 Members' saved Groups, Sets, Radar scans and funnels: backed up, then deleted (Angus, 13 Dec 2026).
-- The engine is being rebuilt from the signals up (signals, then Groups, Sets, funnels). Members' saved work was
-- built on the old signals, so it is cleared and members rebuild from the corrected baseline once it is checked.
--
-- What is deleted (members' own items only):
--   * Groups and Sets saved by members (analysis_configs with an owner), with all their versions, publications,
--     shares and publication log;
--   * members' Radar scans (prism_scans), with their run history, except the built-in alerts (their on/off
--     switches for MarketNavi's provided alerts, redone in the Sets step);
--   * all funnels (every saved funnel is a member's), with their coins and run history;
--   * unsaved editor drafts of Groups, Sets and funnels.
-- What is kept: MarketNavi's provided starter Groups and Sets (no owner), the built-in alerts, every other table.
--
-- Backup first: a full copy of every deleted row goes into the private schema backup_20261213. That schema is not
-- reachable from the app or the API (no grants); only the database owner can read it. If the backup's row counts do
-- not match, the whole file stops and nothing is deleted.
-- It runs in one transaction: all of it happens, or none of it. Run once: a second run stops at the first step.
-- The backup holds members' work tied to their accounts: drop it (drop schema backup_20261213 cascade) once the
-- rebuilt baseline is checked, and treat it as in scope for any member's deletion request until then.

begin;

-- Nothing can be saved into these tables while this runs (reading still works); gives up after 15 s if busy.
set local lock_timeout = '15s';
lock table public.analysis_configs, public.analysis_config_versions, public.analysis_version_publications,
    public.analysis_version_shares, public.analysis_publication_log, public.prism_scans, public.prism_scan_runs,
    public.prism_scan_latches, public.funnels, public.funnel_coins, public.funnel_runs, public.editor_drafts
    in exclusive mode;

create schema backup_20261213;                 -- stops here if this file was already run
revoke all on schema backup_20261213 from public, anon, authenticated;

create table backup_20261213.analysis_configs as
    select * from public.analysis_configs where owner_id is not null;
create table backup_20261213.analysis_config_versions as
    select v.* from public.analysis_config_versions v
    where v.config_id in (select id from backup_20261213.analysis_configs);
create table backup_20261213.analysis_version_publications as
    select p.* from public.analysis_version_publications p
    where p.config_id in (select id from backup_20261213.analysis_configs);
create table backup_20261213.analysis_version_shares as
    select s.* from public.analysis_version_shares s
    where s.config_id in (select id from backup_20261213.analysis_configs);
create table backup_20261213.analysis_publication_log as
    select l.* from public.analysis_publication_log l
    where l.config_id in (select id from backup_20261213.analysis_configs);

create table backup_20261213.prism_scans as
    select * from public.prism_scans where builtin is null;
create table backup_20261213.prism_scan_runs as
    select r.* from public.prism_scan_runs r where r.scan_id in (select id from backup_20261213.prism_scans);
create table backup_20261213.prism_scan_latches as
    select l.* from public.prism_scan_latches l where l.scan_id in (select id from backup_20261213.prism_scans);

create table backup_20261213.funnels as select * from public.funnels;
create table backup_20261213.funnel_coins as select * from public.funnel_coins;
create table backup_20261213.funnel_runs as select * from public.funnel_runs;

create table backup_20261213.editor_drafts as select * from public.editor_drafts;

revoke all on schema backup_20261213 from service_role;
revoke all on all tables in schema backup_20261213 from public, anon, authenticated, service_role;

do $$
declare
    n_groups int; n_sets int; n_versions int; n_scans int; n_funnels int; n_drafts int;
begin
    if (select count(*) from backup_20261213.analysis_configs)
         <> (select count(*) from public.analysis_configs where owner_id is not null)
       or (select count(*) from backup_20261213.analysis_config_versions)
         <> (select count(*) from public.analysis_config_versions v join public.analysis_configs c on c.id = v.config_id
             where c.owner_id is not null)
       or (select count(*) from backup_20261213.prism_scans) <> (select count(*) from public.prism_scans where builtin is null)
       or (select count(*) from backup_20261213.funnels) <> (select count(*) from public.funnels)
       or (select count(*) from backup_20261213.funnel_runs) <> (select count(*) from public.funnel_runs)
       or (select count(*) from backup_20261213.editor_drafts) <> (select count(*) from public.editor_drafts) then
        raise exception 'Backup counts do not match: nothing deleted.';
    end if;
    select count(*) filter (where kind = 'group'), count(*) filter (where kind = 'set')
      into n_groups, n_sets from backup_20261213.analysis_configs;
    select count(*) into n_versions from backup_20261213.analysis_config_versions;
    select count(*) into n_scans from backup_20261213.prism_scans;
    select count(*) into n_funnels from backup_20261213.funnels;
    select count(*) into n_drafts from backup_20261213.editor_drafts;
    raise notice 'Backed up, now deleting: % Groups, % Sets (% versions), % Radar scans, % funnels, % drafts.',
        n_groups, n_sets, n_versions, n_scans, n_funnels, n_drafts;
end $$;

delete from public.analysis_publication_log where config_id in (select id from backup_20261213.analysis_configs);
delete from public.analysis_configs where owner_id is not null;      -- versions, publications and shares go with them
delete from public.prism_scans where builtin is null;                -- run history and latches go with them
delete from public.funnels;                                          -- coins and run history go with them
delete from public.editor_drafts;

commit;

-- The result (the SQL editor shows this table): what was backed up, and what is left
select 'backed up: member Groups' as what, count(*) as rows from backup_20261213.analysis_configs where kind = 'group'
union all select 'backed up: member Sets', count(*) from backup_20261213.analysis_configs where kind = 'set'
union all select 'backed up: Radar scans', count(*) from backup_20261213.prism_scans
union all select 'backed up: funnels', count(*) from backup_20261213.funnels
union all select 'backed up: drafts', count(*) from backup_20261213.editor_drafts
union all select 'left: member Groups and Sets (should be 0)', count(*) from public.analysis_configs where owner_id is not null
union all select 'left: provided starters (kept)', count(*) from public.analysis_configs where owner_id is null
union all select 'left: Radar scans (built-in alerts only)', count(*) from public.prism_scans
union all select 'left: funnels (should be 0)', count(*) from public.funnels
union all select 'left: drafts (should be 0)', count(*) from public.editor_drafts;
