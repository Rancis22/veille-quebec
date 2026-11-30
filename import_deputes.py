import os
import pandas as pd
from supabase import create_client

url = os.environ.get("SUPABASE_URL")
key = os.environ.get("SUPABASE_KEY")
supabase = create_client(url, key)

try:
    df = pd.read_csv("deputees_deputes_en_fonction.csv", sep=None, engine="python", encoding="utf-8-sig")
except UnicodeDecodeError:
    df = pd.read_csv("deputees_deputes_en_fonction.csv", sep=None, engine="python", encoding="latin-1")

df.columns = [c.strip().replace('\ufeff', '') for c in df.columns]
print("Colonnes :", list(df.columns))

deputes_dict = {}

for _, row in df.iterrows():
    val_id = row[df.columns[0]]
    if pd.isna(val_id):
        continue
    dep_id = int(float(val_id))
    
    nom_complet = f"{str(row.get('Prenom', '')).strip()} {str(row.get('Nom', '')).strip()}"
    circonscription = str(row.get("Circonscription", "")).strip()
    
    parti = ""
    fonction = ""
    for col in df.columns:
        c = col.lower()
        if "allegeance" in c or "allégeance" in c or "parti" in c:
            if pd.notna(row[col]):
                parti = str(row[col]).strip()
        if "fonction" in c or "titre" in c:
            if pd.notna(row[col]):
                fonction = str(row[col]).strip()
                
    if dep_id not in deputes_dict:
        deputes_dict[dep_id] = {
            "id": dep_id,
            "nom_complet": nom_complet,
            "circonscription": circonscription,
            "parti": parti,
            "role": fonction
        }
    elif fonction and fonction not in deputes_dict[dep_id]["role"]:
        deputes_dict[dep_id]["role"] = f"{deputes_dict[dep_id]['role']} | {fonction}".strip(" | ")

liste = list(deputes_dict.values())
print("Total trouvé :", len(liste))

supabase.table("deputes").upsert(liste).execute()
print("SUCCÈS !")
