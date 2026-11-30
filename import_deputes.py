import os
import pandas as pd
from supabase import create_client

url = os.environ.get("SUPABASE_URL")
key = os.environ.get("SUPABASE_KEY")
supabase = create_client(url, key)

# Lecture du fichier CSV déposé dans votre dépôt GitHub
try:
    df = pd.read_csv("deputees_deputes_en_fonction.csv", sep=None, engine="python", encoding="utf-8")
except UnicodeDecodeError:
    df = pd.read_csv("deputees_deputes_en_fonction.csv", sep=None, engine="python", encoding="latin-1")

deputes_dict = {}

for _, row in df.iterrows():
    dep_id = row.get("Id")
    if pd.isna(dep_id):
        continue
    dep_id = int(dep_id)
    
    nom_complet = f"{str(row.get('Prenom', '')).strip()} {str(row.get('Nom', '')).strip()}"
    circonscription = str(row.get("Circonscription", "")).strip()
    
    # Recherche dynamique des colonnes parti et fonction (avec ou sans accents)
    parti = ""
    fonction = ""
    for col in df.columns:
        if "allegeance" in col.lower() or "allégeance" in col.lower() or "parti" in col.lower():
            if pd.notna(row[col]):
                parti = str(row[col]).strip()
        if "fonction" in col.lower() or "titre" in col.lower():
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

supabase.table("deputes").upsert(liste_deputes).execute()
print("Importation réussie dans Supabase !")
