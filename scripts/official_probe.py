"""Print the layout of official planning datasets (run in GitHub Actions: gov.uk isn't reachable everywhere)."""
import io, urllib.request, pandas as pd
U = {
 "PS2": "https://assets.publishing.service.gov.uk/media/6ab2813aa9c3d267bcccecfc/PS2_data_-_open_data_table__202606_.csv",
 "PS1": "https://assets.publishing.service.gov.uk/media/6ab28129734e2435f202ee7c/PS1_data_-_open_data_table__202606_.csv",
 "P151": "https://assets.publishing.service.gov.uk/media/6ab3b649997a4b2950ccedbc/Table_P151.ods",
 "P152": "https://assets.publishing.service.gov.uk/media/6ab3b638734e2435f202ef08/Table_P152_October_2023_to_September_2025_.ods",
 "HDT": "https://assets.publishing.service.gov.uk/media/6a6c7179862aaf18d9c62aab/HDT_results_2025.ods",
}
def get(u):
    return urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0 terrayne-data"}), timeout=180).read()
for k, u in U.items():
    try:
        b = get(u)
        if u.endswith(".csv"):
            df = pd.read_csv(io.BytesIO(b), encoding="latin-1", low_memory=False)
            print(f"\n=== {k} csv {df.shape}\nCOLS {list(df.columns)}")
            lon = df[df.apply(lambda r: r.astype(str).str.contains("Croydon").any(), axis=1)]
            print(lon.tail(3).to_string()[:3000])
        else:
            x = pd.read_excel(io.BytesIO(b), engine="odf", sheet_name=None, header=None)
            for sh, df in x.items():
                print(f"\n=== {k} sheet {sh} {df.shape}")
                print(df.head(12).to_string()[:2500])
                c = df[df.apply(lambda r: r.astype(str).str.contains("Croydon").any(), axis=1)]
                print("CROYDON ROWS:", c.head(3).to_string()[:1500])
    except Exception as e:
        print(k, "FAILED", e)
