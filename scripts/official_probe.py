"""Print header rows of official planning datasets (GitHub Actions only)."""
import io, urllib.request, pandas as pd
pd.set_option("display.width", 10000); pd.set_option("display.max_columns", 400); pd.set_option("display.max_colwidth", 60)
def get(u):
    return urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0 terrayne-data"}), timeout=180).read()
for k, u in {"PS1": "https://assets.publishing.service.gov.uk/media/6ab28129734e2435f202ee7c/PS1_data_-_open_data_table__202606_.csv",
             "PS2": "https://assets.publishing.service.gov.uk/media/6ab2813aa9c3d267bcccecfc/PS2_data_-_open_data_table__202606_.csv"}.items():
    df = pd.read_csv(io.BytesIO(get(u)), encoding="latin-1", low_memory=False, header=None, nrows=8)
    print(f"\n=== {k}")
    for i in range(8):
        row = [str(x) for x in df.iloc[i].tolist()]
        print(i, " | ".join(f"{j}:{v}" for j, v in enumerate(row) if v != "nan")[:6000])
for k, u, sh in [("P151", "https://assets.publishing.service.gov.uk/media/6ab3b649997a4b2950ccedbc/Table_P151.ods", "Table_P151a"),
                 ("P152", "https://assets.publishing.service.gov.uk/media/6ab3b638734e2435f202ef08/Table_P152_October_2023_to_September_2025_.ods", "P152a")]:
    df = pd.read_excel(io.BytesIO(get(u)), engine="odf", sheet_name=sh, header=None, nrows=10)
    print(f"\n=== {k}")
    for i in range(10):
        row = [str(x) for x in df.iloc[i].tolist()]
        print(i, " | ".join(f"{j}:{v}" for j, v in enumerate(row) if v != "nan")[:4000])
