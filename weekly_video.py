"""Measure (throwaway branch): the fix on Yahoo's real rows, against the real end-of-day prices from hourly bars."""
import warnings; warnings.filterwarnings("ignore")
import numpy as np, pandas as pd, yfinance as yf, cf_markets, data_fetchers as df, chart_data
q=lambda x:(round(float(np.median(x)),1),round(float(np.percentile(x,95)),1),len(x)) if len(x) else None
print("each: median, 95th percentile, days; in 1/100 of 1%")
for t in cf_markets.listed("forex"):
    k=yf.Ticker(t); raw=k.history(period="2y",interval="1d",auto_adjust=False); meta=k.history_metadata; h=k.history(period="729d",interval="1h",auto_adjust=False)
    fixed=df.fill_late_session(t,raw,{n:meta.get(n) for n in chart_data._META}); h=h.tz_convert(raw.index.tz); end=h["Close"].groupby(h.index.normalize()).last()
    miss=lambda f,sel:[abs(c/end[i]-1)*1e4 for i,c in f["Close"].dropna().items() if i in end.index and sel(i)]
    mt=lambda i:i.dayofweek<4; fr=lambda i:i.dayofweek==4; ch=fixed["Close"].pct_change().dropna(); tr=end.reindex(fixed.index).pct_change()
    old=raw["Close"].dropna(); old=old[old.index.dayofweek<5].pct_change(); wk=fixed["Close"].resample("W").last().pct_change(); wt=end.reindex(fixed.index).resample("W").last().pct_change(); wo=raw["Close"].dropna().resample("W").last().pct_change()
    side=lambda a,b:round(float((np.sign(a.reindex(b.index))==np.sign(b))[b.abs()>0.0005].mean()*100))
    print(f"{t}: Mon-Thu before {q(miss(raw,mt))} after {q(miss(fixed,mt))} | Fri before {q(miss(raw,fr))} after {q(miss(fixed,fr))} | day's direction right: before {side(old,tr)}% after {side(ch,tr)}% | week's: before {side(wo,wt)}% after {side(wk,wt)}% | rows {len(raw)}->{len(fixed)} last {[str(i.date()) for i in fixed.index[-2:]]} vs hourly end bp {[round(abs(float(fixed['Close'].iloc[j])/float(end.get(fixed.index[j],np.nan))-1)*1e4,1) for j in (-2,-1)]}")
L=yf.Ticker("EURUSD=X").history(period="max",interval="1d",auto_adjust=False); F=df.currency_days("EURUSD=X",L,{}); c=(F["Close"]!=L["Close"].reindex(F.index)); print("EURUSD rows changed by year", {int(y):round(float(v),2) for y,v in c.groupby(c.index.year).mean().items() if y<2013 or y>2024})
