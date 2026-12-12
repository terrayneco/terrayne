import io, urllib.request, pandas as pd
UA = {"User-Agent": "terrayne.co data bot"}
b = urllib.request.urlopen(urllib.request.Request("https://assets.publishing.service.gov.uk/media/6a2bf816e50716856ed4afdd/Live_Table_615.ods", headers=UA), timeout=300).read()
df = pd.read_excel(io.BytesIO(b), engine="odf", sheet_name="All_long_term_vacants", header=None)
print(df.shape)
for i in range(12):
    print(i, [repr(v)[:18] for v in df.iloc[i].tolist()[:12]])
