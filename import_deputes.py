import os
import pandas as pd
from supabase import create_client

# Connexion à Supabase via vos secrets GitHub
url = os.environ.get("SUPABASE_URL")
key = os.environ.get("SUPABASE_KEY")
supabase = create_client(url, key)

# Téléchargement direct du fichier officiel de Données Québec
csv_url = "https://donneesquebec.ca"
df = pd.read_csv(csv_url, sep=None, engine="python")

# Nettoyage et regroupement pour obtenir les 127 élus uniques
deputes_dict = {}

for _, row in df.iterrows():
    dep_id = row.get("Id")
    if pd.isna(dep_id):
        continue
    dep_id = int(dep_id)
    
    nom_complet = f"{str(row.get('Prenom', '')).strip()} {str(row.get('Nom', '')).strip()}"
    circonscription = str(row.get("Circonscription", "")).strip()
    parti = str(row.get("Allegeance_politique", "")).strip()
    fonction = str(row.get("Fonction_Titre", "")).strip() if pd.notna(row.get("Fonction_Titre")) else ""
    
    if dep_id not in deputes_dict:
        deputes_dict[dep_id] = {
            "id": dep_id,
            "nom_complet": nom_complet,
            "circonscription": circonscription,
            "parti": parti,
            "role": fonction
        }
    else:
        # Si le député a plusieurs fonctions, on les combine
        if fonction and fonction not in deputes_dict[dep_id]["role"]:
            deputes_dict[dep_id]["role"] += f" | {fonction}"

liste_deputes = list(deputes_dict.values())
print(f"Nombre de députés uniques trouvés : {len(liste_deputes)}")

# Envoi vers Supabase (mise à jour automatique si déjà présent)
supabase.table("deputes").upsert(liste_deputes).execute()
print("Importation réussie dans Supabase !")
