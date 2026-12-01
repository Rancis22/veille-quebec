import os
import re
import json
import httpx
from datetime import datetime, timezone
from supabase import create_client

url = os.environ.get("SUPABASE_URL")
key = os.environ.get("SUPABASE_KEY")
supabase = create_client(url, key)

# 1. Charger la liste des 127 députés
res = supabase.table("deputes").select("id, nom_complet, circonscription, parti, role").execute()
deputes = res.data or []
print(f"Députés chargés : {len(deputes)}")

def nettoyer_html(texte):
    return re.sub(r'<[^<]+?>', '', texte or '').strip()

def associer_depute(texte_complet):
    depute_id = None
    lieu = None
    for dep in deputes:
        nom = dep["nom_complet"].lower()
        circo = dep["circonscription"].lower()
        if nom in texte_complet:
            depute_id = dep["id"]
            lieu = dep["circonscription"]
            break
        elif circo in texte_complet and len(circo) > 4:
            lieu = dep["circonscription"]
    return depute_id, lieu

# 2A. Source 1 : API officielle de Données Québec (Publications et jeux de données des ministères)
try:
    resp_dq = httpx.get(
        "https://donneesquebec.ca",
        headers={"User-Agent": "VeilleParlementaireQuebec/1.0"},
        follow_redirects=True,
        timeout=15.0
    )
    print(f"Source 'Données Québec' -> Statut HTTP {resp_dq.status_code}")
    if resp_dq.status_code == 200:
        results = resp_dq.json().get("result", {}).get("results", [])
        print(f"  Publications trouvées : {len(results)}")
        for pkg in results:
            titre = pkg.get("title", "").strip()
            org = pkg.get("organization", {}).get("title", "Gouvernement du Québec")
            notes = nettoyer_html(pkg.get("notes", ""))
            lien = f"https://donneesquebec.ca{pkg.get('name', '')}"
            dt = pkg.get("metadata_modified", datetime.now(timezone.utc).isoformat())

            texte_complet = f"{titre} {notes} {org}".lower()
            dep_id, lieu = associer_depute(texte_complet)

            activite = {
                "depute_id": dep_id,
                "date_publication": dt,
                "type_activite": f"Gouvernement • {org}",
                "titre": titre,
                "resume_ia": notes[:350] + "..." if len(notes) > 350 else notes,
                "lieu": lieu or "Québec",
                "source_url": lien
            }
            try:
                supabase.table("activites").upsert(activite, on_conflict="source_url", ignore_duplicates=True).execute()
            except Exception as e:
                print(f"  Erreur Supabase DQ : {e}")
except Exception as e:
    print(f"Erreur Données Québec : {e}")

# 2B. Source 2 : API ouverte de Radio-Canada (Fil d'actualités Politique et Régions)
try:
    resp_rc = httpx.get(
        "https://radio-canada.ca",
        headers={"User-Agent": "VeilleParlementaireQuebec/1.0"},
        follow_redirects=True,
        timeout=15.0
    )
    print(f"Source 'Radio-Canada API' -> Statut HTTP {resp_rc.status_code}")
    if resp_rc.status_code == 200:
        data_rc = resp_rc.json()
        items = data_rc.get("items", []) if isinstance(data_rc, dict) else []
        print(f"  Articles Radio-Canada : {len(items)}")
        for item in items:
            titre = nettoyer_html(item.get("title", ""))
            resume = nettoyer_html(item.get("summary", ""))
            lien = item.get("url", "")
            if lien and not lien.startswith("http"):
                lien = "https://radio-canada.ca" + lien
            if not titre or not lien:
                continue

            texte_complet = f"{titre} {resume}".lower()
            dep_id, lieu = associer_depute(texte_complet)
            dt = item.get("publishedAt", datetime.now(timezone.utc).isoformat())

            activite = {
                "depute_id": dep_id,
                "date_publication": dt,
                "type_activite": "Actualité Politique (Radio-Canada)",
                "titre": titre,
                "resume_ia": resume[:350] + "..." if len(resume) > 350 else resume,
                "lieu": lieu,
                "source_url": lien
            }
            try:
                supabase.table("activites").upsert(activite, on_conflict="source_url", ignore_duplicates=True).execute()
            except Exception as e:
                print(f"  Erreur Supabase RC : {e}")
except Exception as e:
    print(f"Erreur Radio-Canada API : {e}")

# 3. Exporter les 100 dernières activités dans donnees.json
res_act = supabase.table("activites").select("*, deputes(nom_complet, circonscription, parti, role)").order("date_publication", desc=True).limit(100).execute()
donnees_export = res_act.data or []

with open("donnees.json", "w", encoding="utf-8") as f:
    json.dump(donnees_export, f, ensure_ascii=False, indent=2)

print(f"SUCCÈS ! {len(donnees_export)} activités exportées dans donnees.json.")
