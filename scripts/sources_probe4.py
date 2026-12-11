import io, urllib.request
import pandas as pd
UA = {"User-Agent": "terrayne.co data bot (hello@terrayne.co)"}
b = urllib.request.urlopen(urllib.request.Request("https://data.london.gov.uk/download/2o8xd/0ff48fbb-5119-4af1-9692-d0fa57093371/Affordable%20Housing%20Starts%20and%20Completions%20-%20end%20of%20March%202025.xlsx", headers=UA), timeout=300).read()
df = pd.read_excel(io.BytesIO(b), sheet_name="Table 2 - All Programmes by LA", header=None)
pd.set_option("display.width", 400); pd.set_option("display.max_columns", 30)
for i in range(min(16, len(df))):
    print(i, [str(v)[:22] for v in df.iloc[i].tolist()])
print(len(df))
