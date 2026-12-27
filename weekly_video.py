"""Probe (throwaway branch), 27 Dec 2026: which moment is Yahoo's daily currency close? Aggregate differences only, in 1/100 of 1%."""
import io, sys, numpy as np, pandas as pd, requests, yfinance as yf, cf_markets
sys.argv
pairs=[k for k in (getattr(cf_markets,"FOREX",None) or {})] or None
import inspect
if not pairs:
    import re; pairs=sorted(set(re.findall(r'"([A-Z]{6}=X)"',open("cf_markets.py").read())))
print("pairs",len(pairs),pairs)
bp=lambda a,b: abs(a/b-1)*1e4
fred={"EURUSD=X":("DEXUSEU",1),"GBPUSD=X":("DEXUSUK",1),"USDJPY=X":("DEXJPUS",1),"AUDUSD=X":("DEXUSAL",1),"USDCAD=X":("DEXCAUS",1),"USDCHF=X":("DEXSZUS",1),"NZDUSD=X":("DEXUSNZ",1),"USDMXN=X":("DEXMXUS",1),"USDINR=X":("DEXINUS",1),"USDCNY=X":("DEXCHUS",1)}
def med(x): x=[v for v in x if np.isfinite(v)]; return (round(float(np.median(x)),1),len(x)) if x else None
for t in [*pairs,"DX-Y.NYB","GC=F","CL=F"]:
    try:
        d=yf.Ticker(t).history(period="730d",interval="1d",auto_adjust=False); h=yf.Ticker(t).history(period="729d",interval="1h",auto_adjust=False)
        h.index=h.index.tz_convert("UTC"); hc=h["Close"]; hs=h.index.values
        tz=d.index.tz; res={}
        d=d[d.index.dayofweek<5]
        def at(m):
            i=np.searchsorted(hs,np.datetime64(m.tz_convert("UTC").tz_localize(None)))-1       # the last hour that started before m
            return hc.iloc[i] if i>=0 and (m-h.index[i])<=pd.Timedelta(hours=4) else np.nan
        def local(i,zone,hh,plus=0): return (pd.Timestamp(i.date())+pd.Timedelta(days=plus,hours=hh)).tz_localize(zone)
        moments={"NY 17:00 the evening BEFORE":lambda i: local(i,"America/New_York",17,-1),"London midnight starting the day":lambda i: local(i,"Europe/London",0),
                 "London midnight ending the day":lambda i: local(i,"Europe/London",0,1),"NY 17:00 of the day":lambda i: local(i,"America/New_York",17)}
        body=d.iloc[2:-2]
        line=[]
        for n,f in moments.items():
            for season,sel in (("winter",[11,12,1,2]),("summer",[4,5,6,7,8,9])):
                line.append(f"{n} [{season}] {med([bp(c,at(f(i))) for i,c in body['Close'].items() if i.month in sel])}")
        print("\n"+t,"zone",tz,"bars",len(d)); print("  close: "+"\n         ".join(line))
        print("  open==close within 1bp:",round(float((bp(d["Open"],d["Close"])<1).mean()),2),"| last 3 bars open-close bp",[round(float(bp(a,b)),1) for a,b in zip(d["Open"][-3:],d["Close"][-3:])],[str(x.date()) for x in d.index[-3:]])
        # high/low: which day's hours do they belong to?
        g=h.groupby((h.index.tz_convert("Europe/London")).date)["High"].max(); hi={0:[],-1:[],1:[]}
        for i,v in body["High"].items():
            for k in hi:
                x=g.get((i+pd.Timedelta(days=k)).date()); 
                if x: hi[k].append(bp(v,x))
        print("  high belongs to: same day",med(hi[0]),"day before",med(hi[-1]),"day after",med(hi[1]))
        # close outside its own high/low?
        print("  next bar's close as this day's close vs NY17:",med([bp(n,at(moments['NY 17:00 of the day'](i))) for i,n in zip(body.index[:-1],body['Close'].iloc[1:]) if (i.dayofweek<4)]), "Fri->Mon",med([bp(n,at(moments['NY 17:00 of the day'](i))) for i,n in zip(body.index[:-1],body['Close'].iloc[1:]) if (i.dayofweek==4)]))
        if t in fred:
            f=pd.read_csv(io.StringIO(requests.get(f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={fred[t][0]}",timeout=40).text)); f.columns=["d","v"]; f=pd.to_numeric(f.set_index("d")["v"],errors="coerce").dropna()
            L=yf.Ticker(t).history(period="max",interval="1d",auto_adjust=False); L=L[L.index.dayofweek<5]; c=pd.Series(L["Close"].values,index=[str(x.date()) for x in L.index]); nx=c.shift(-1)
            for a,b in (("2006","2009"),("2010","2014"),("2015","2019"),("2020","2023"),("2024","2025"),("2026","2026")):
                j=[x for x in f.index if a<=x[:4]<=b and x in c.index]
                print(f"  Federal Reserve noon rate {a}-{b}: Yahoo's same date",med([bp(c[x],f[x]) for x in j]),"| Yahoo's NEXT date",med([bp(nx[x],f[x]) for x in j]))
    except Exception as e: print(t,"failed",type(e).__name__,str(e)[:150])
try:
    rows=[]; s=int((pd.Timestamp.now(tz="UTC")-pd.Timedelta(days=700)).timestamp()*1000)
    while True:
        r=requests.get("https://data-api.binance.vision/api/v3/klines",params={"symbol":"EURUSDT","interval":"1h","startTime":s,"limit":1000},timeout=30).json()
        if not r: break
        rows+=r; s=r[-1][0]+1
        if len(r)<1000: break
    b=pd.Series({pd.Timestamp(x[0],unit="ms",tz="UTC"):float(x[4]) for x in rows}); d=yf.Ticker("EURUSD=X").history(period="700d",interval="1d",auto_adjust=False)
    for off in (-2,-1,0,1,2,6,12,18,22,24): print("Binance EURUSDT, hours after the date's midnight UTC",off,med([bp(c,b.get(pd.Timestamp(i.date(),tz="UTC")+pd.Timedelta(hours=off-1),np.nan)) for i,c in d["Close"].items()]))
except Exception as e: print("binance",type(e).__name__,str(e)[:200])
