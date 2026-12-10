-- Disk IO check (10 Dec 2026: Supabase warned the project is using up its Disk IO budget).
-- READ ONLY: changes nothing. Paste it into Supabase › SQL Editor, press Run, and share the table it shows.
-- One table, four parts: since when the counts run; the queries that read most from disk; the largest tables
-- (including the database clock's own logs, cron.job_run_details and net._http_response, which grow by themselves);
-- and the tables read most often from end to end (a full scan, the usual cause of heavy disk reading).
-- It shows table names, sizes and query shapes only, never members' rows.

with since as (
  select 0 as ord, 'Counting since'::text as section, 'statistics last reset'::text as item,
         coalesce(stats_reset::text, 'database start')::text as detail, 0::float8 as sort
  from pg_stat_database where datname = current_database()
),
top_reads as (
  select 1 as ord, 'Queries reading most from disk'::text as section,
         left(regexp_replace(query, '\s+', ' ', 'g'), 160)::text as item,
         format('%s calls; %s MB read from disk, %s MB from memory; %s s in all',
                calls, round(shared_blks_read * 8 / 1024.0, 1), round(shared_blks_hit * 8 / 1024.0, 1),
                round((total_exec_time / 1000)::numeric))::text as detail,
         shared_blks_read::float8 as sort
  from extensions.pg_stat_statements
  order by shared_blks_read desc
  limit 15
),
big as (
  select 2 as ord, 'Largest tables'::text as section, (n.nspname || '.' || c.relname)::text as item,
         format('%s; about %s rows; %s full scans, %s index scans',
                pg_size_pretty(pg_total_relation_size(c.oid)), greatest(c.reltuples, 0)::bigint,
                coalesce(s.seq_scan, 0), coalesce(s.idx_scan, 0))::text as detail,
         pg_total_relation_size(c.oid)::float8 as sort
  from pg_class c
  join pg_namespace n on n.oid = c.relnamespace
  left join pg_stat_all_tables s on s.relid = c.oid
  where c.relkind in ('r', 'p', 'm') and n.nspname not in ('pg_catalog', 'information_schema', 'pg_toast')
  order by pg_total_relation_size(c.oid) desc
  limit 15
),
scans as (
  select 3 as ord, 'Most rows read by full scans'::text as section, (schemaname || '.' || relname)::text as item,
         format('%s full scans read %s rows; %s index scans', seq_scan, seq_tup_read, coalesce(idx_scan, 0))::text as detail,
         seq_tup_read::float8 as sort
  from pg_stat_all_tables
  where schemaname not in ('pg_catalog', 'information_schema', 'pg_toast')
  order by seq_tup_read desc
  limit 10
)
select section, item, detail
from (select * from since union all select * from top_reads union all select * from big union all select * from scans) x
order by ord, sort desc;
