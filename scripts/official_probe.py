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
h=get(pages["epc"],False);l=[u for u in re.findall(r'https://assets\.publishing\.service\.gov\.uk/[^"\s<>]+\.(?:ods|xlsx)',h) if re.search(r"NB1",u,re.I)]
if l:show(l[0],r"NB1|LA|local")
h=get(pages["build"],False);l=[u for u in re.findall(r'https://assets\.publishing\.service\.gov\.uk/[^"\s<>]+\.(?:ods|xlsx)',h) if re.search(r"253",u)]
if l:show(l[0],r"253|Q|quarter")
h=get(pages["supply"],False);l=[u for u in re.findall(r'https://assets\.publishing\.service\.gov\.uk/[^"\s<>]+\.(?:ods|xlsx)',h) if re.search(r"122",u)]
if l:show(l[0],r"122")
