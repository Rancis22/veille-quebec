import os
import re
import json
import httpx
import feedparser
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

# 2A. Source 1 : Flux JSON ouverts des actualités québécoises (agrège Radio-Canada, La Presse, Le Devoir, communiqués)
flux_json = [
    {"url": "https://reddit.com", "type": "Actualité Québec"},
    {"url": "https://reddit.com", "type": "Politique Québec"}
]

for source in flux_json:
    try:
        resp = httpx.get(
            source["url"],
            headers={"User-Agent": "VeilleParlementaireQuebec/1.0 (Projet citoyen)"},
            follow_redirects=True,
            timeout=15.0
        )
        print(f"Source '{source['type']}' -> Statut HTTP {resp.status_code}")
        if resp.status_code == 200:
            posts = resp.json().get("data", {}).get("children", [])
            print(f"  Articles récupérés : {len(posts)}")
            for p in posts:
                d = p.get("data", {})
                titre = nettoyer_html(d.get("title", ""))
                lien = d.get("url", "").strip()
                resume = nettoyer_html(d.get("selftext", "")) or f"Source : {d.get('domain', 'Média québécois')}"
                if not titre or not lien or "reddit.com" in lien:
                    continue

                texte_complet = f"{titre} {resume}".lower()
                dep_id, lieu = associer_depute(texte_complet)
                dt = datetime.fromtimestamp(d.get("created_utc", datetime.now(timezone.utc).timestamp()), tz=timezone.utc).isoformat()

                activite = {
                    "depute_id": dep_id,
                    "date_publication": dt,
                    "type_activite": source["type"],
                    "titre": titre,
                    "resume_ia": resume[:350] + "..." if len(resume) > 350 else resume,
                    "lieu": lieu,
                    "source_url": lien
                }
                try:
                    supabase.table("activites").upsert(activite, on_conflict="source_url", ignore_duplicates=True).execute()
                except Exception as e:
                    print(f"  Erreur Supabase : {e}")
    except Exception as e:
        print(f"Erreur sur '{source['type']}' : {e}")

# 2B. Source 2 : API Ouverte de Données Québec (Nouveaux jeux de données et publications gouvernementales)
try:
    resp_dq = httpx.get(
        "https://donneesquebec.ca",
        headers={"User-Agent": "VeilleParlementaireQuebec/1.0"},
        timeout=15.0
    )
    print(f"Source 'Données Québec' -> Statut HTTP {resp_dq.status_code}")
    if resp_dq.status_code == 200:
        results = resp_dq.json().get("result", {}).get("results", [])
        for pkg in results:
            titre = pkg.get("title", "").strip()
            org = pkg.get("organization", {}).get("title", "Gouvernement du Québec")
            notes = nettoyer_html(pkg.get("notes", ""))
            lien = f"https://donneesquebec.ca{pkg.get('name', '')}"
            dt = pkg.get("metadata_modified", datetime.now(timezone.utc).isoformat())

            activite = {
                "depute_id": None,
                "date_publication": dt,
                "type_activite": f"Publication officielle ({org})",
                "titre": titre,
                "resume_ia": notes[:350] + "..." if len(notes) > 350 else notes,
                "lieu": "Québec",
                "source_url": lien
            }
            try:
                supabase.table("activites").upsert(activite, on_conflict="source_url", ignore_duplicates=True).execute()
            except Exception as e:
                print(f"  Erreur Supabase DQ : {e}")
except Exception as e:
    print(f"Erreur Données Québec : {e}")

# 3. Exporter les 100 dernières activités dans donnees.json
res_act = supabase.table("activites").select("*, deputes(nom_complet, circonscription, parti, role)").order("date_publication", desc=True).limit(100).execute()
donnees_export = res_act.data or []

with open("donnees.json", "w", encoding="utf-8") as f:
    json.dump(donnees_export, f, ensure_ascii=False, indent=2)

print(f"SUCCÈS ! {len(donnees_export)} activités exportées dans donnees.json.")
