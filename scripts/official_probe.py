"""Find and print the layout of extra official datasets (GitHub Actions only)."""
import io, re, urllib.request, pandas as pd
UA={"User-Agent":"Mozilla/5.0 terrayne-data"}
def get(u,b=True):
    r=urllib.request.urlopen(urllib.request.Request(u,headers=UA),timeout=180).read();return r if b else r.decode("utf-8","replace")
pages={"epc":"https://www.gov.uk/government/statistical-data-sets/live-tables-on-energy-performance-of-buildings-certificates",
       "supply":"https://www.gov.uk/government/statistical-data-sets/live-tables-on-net-supply-of-housing",
       "build":"https://www.gov.uk/government/statistical-data-sets/live-tables-on-house-building"}
for k,p in pages.items():
    try:
        h=get(p,False);links=sorted(set(re.findall(r'https://assets\.publishing\.service\.gov\.uk/[^"\s<>]+\.(?:ods|xlsx|csv)',h)))
        print(f"\n##### {k}: {len(links)} files");[print(" ",u) for u in links[:60]]
    except Exception as e: print(k,"ERR",e)
def show(u,pat):
    try:
        x=pd.read_excel(io.BytesIO(get(u)),engine="odf" if u.endswith(".ods") else None,sheet_name=None,header=None)
        print(f"\n===== {u}\nsheets:",list(x)[:30])
        for n,df in x.items():
            if not re.search(pat,n,re.I):continue
            print(f"--- sheet {n} shape {df.shape}")
            for i in range(min(12,len(df))):print(i," | ".join(f"{j}:{v}" for j,v in enumerate(df.iloc[i].tolist()) if str(v)!="nan")[:900])
            m=df[df.apply(lambda r:r.astype(str).str.contains("Croydon").any(),axis=1)]
            for i,r in m.head(2).iterrows():print("CROYDON",i," | ".join(f"{j}:{v}" for j,v in enumerate(r.tolist()) if str(v)!="nan")[:1200])
            break
    except Exception as e: print(u,"ERR",e)
u="https://assets.publishing.service.gov.uk/media/6ae0bb50e4367e5c8b046788/NB1-_New_Domestic_Properties.ods"
df=pd.read_excel(io.BytesIO(get(u)),engine="odf",sheet_name="NB1_by_LA",header=None)
print("shape",df.shape)
for i in range(8):print(i," | ".join(f"{j}:{v}" for j,v in enumerate(df.iloc[i].tolist()) if str(v)!="nan")[:600])
m=df[df.apply(lambda r:r.astype(str).str.contains("Croydon").any(),axis=1)]
print("croydon rows",len(m))
for i,r in m.head(3).iterrows():print(i," | ".join(f"{j}:{v}" for j,v in enumerate(r.tolist()) if str(v)!="nan")[:600])
for i,r in m.tail(3).iterrows():print(i," | ".join(f"{j}:{v}" for j,v in enumerate(r.tolist()) if str(v)!="nan")[:600])
