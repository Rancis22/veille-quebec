import os
import pandas as pd
from supabase import create_client

url = os.environ.get("SUPABASE_URL")
key = os.environ.get("SUPABASE_KEY")
supabase = create_client(url, key)

# Lecture avec utf-8-sig pour supprimer le caractère invisible en début de fichier
try:
    df = pd.read_csv("deputees_deputes_en_fonction.csv", sep=None, engine="python", encoding="utf-8-sig")
except UnicodeDecodeError:
    df = pd.read_csv("deputees_deputes_en_fonction.csv", sep=None, engine="python", encoding="latin-1")

# Nettoyage des espaces ou caractères spéciaux dans les noms de colonnes
df.columns = [c.strip().replace('\ufeff', '') for c in df.columns]
print("Colonnes détectées :", list(df.columns))

deputes_dict = {}

for _, row in df.iterrows():
    # On prend la première colonne (Id) quelle que soit sa casse
    dep_id = row.iloc[0]
    if pd.isna(dep_id):
        continue
    try:
        dep_id = int(float(dep_id))
    except ValueError:
        continue
    
    nom_complet = f"{str(row.get('Prenom', '')).strip()} {str(row.get('Nom', '')).strip()}"
    circonscription = str(row.get("Circonscription", "")).strip()
    
    parti = ""
    fonction = ""
    for col in df.columns:
        col_low = col.lower()
        if "allegeance" in col_low or "allégeance" in col_low or "parti" in col_low:
            if pd.notna(row[col]):
                parti = str(row[col]).strip()
        if "fonction" in col_low or "titre" in col_low:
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
    else:
        if fonction and fonction not in deputes_dict[dep_id]["role"]:
            deputes_dict[dep_id]["role"] = f"{deputes_dict[dep_id]['role']} | {fonction}".strip(" | ")

liste_deputes = list(deputes_dict.values())
print(f"Nombre de députés uniques trouvés : {len(liste_deputes)}")

if len(liste_deputes) > 0:
    supabase.table("deputes").upsert(liste_deputes).execute()
    print("Importation réussie dans Supabase !")
else:
    raise ValueError("Aucun député trouvé dans le CSV !")
