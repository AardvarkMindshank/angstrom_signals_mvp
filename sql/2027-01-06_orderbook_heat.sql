-- 📚 The order-book heatmap (5 Dec 2026): the data service records Bitcoin's and Ethereum's futures order books on
-- Binance once a minute (service/orderbook.py) and keeps the last day here, so a restart of the service picks up
-- where it left off. One row per coin per minute: the price (mid), the band width (step) and the waiting orders in
-- US dollars by price band (bids below, asks above). Only the data service writes and reads it (service role key);
-- members see it through the service. Rows older than about a day are removed by the service. Safe to run again.

create table if not exists public.orderbook_heat (
    symbol text not null,              -- BTCUSDT, ETHUSDT
    at bigint not null,                -- the minute, in seconds since 1970 (UTC)
    mid numeric not null,
    step numeric not null,
    bids jsonb not null default '{}'::jsonb,
    asks jsonb not null default '{}'::jsonb,
    primary key (symbol, at)
);

alter table public.orderbook_heat enable row level security;
revoke all on public.orderbook_heat from anon;
revoke all on public.orderbook_heat from authenticated;
