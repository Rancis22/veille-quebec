import os
import json
import feedparser
from datetime import datetime
from time import mktime
from supabase import create_client

url = os.environ.get("SUPABASE_URL")
key = os.environ.get("SUPABASE_KEY")
supabase = create_client(url, key)

# 1. Charger la liste des 127 députés
res = supabase.table("deputes").select("id, nom_complet, circonscription, parti, role").execute()
deputes = res.data or []

# 2. Flux RSS officiels
flux_rss = [
    {"url": "https://newswire.ca", "type": "Annonce / Communiqué"},
    {"url": "https://assnat.qc.ca", "type": "Assemblée nationale"}
]

for source in flux_rss:
    feed = feedparser.parse(source["url"])
    for entry in feed.entries[:30]:
        titre = entry.get("title", "").strip()
        resume = entry.get("summary", "").strip()
        lien = entry.get("link", "").strip()
        texte_complet = f"{titre} {resume}".lower()

        depute_trouve_id = None
        lieu_trouve = None

        for dep in deputes:
            nom = dep["nom_complet"].lower()
            circo = dep["circonscription"].lower()
            if nom in texte_complet:
                depute_trouve_id = dep["id"]
                lieu_trouve = dep["circonscription"]
                break
            elif circo in texte_complet and len(circo) > 4:
                lieu_trouve = dep["circonscription"]

        mots_cles_qc = ["québec", "ministre", "gouvernement", "assemblée nationale", "projet de loi"]
        if depute_trouve_id or any(mot in texte_complet for mot in mots_cles_qc):
            if hasattr(entry, "published_parsed") and entry.published_parsed:
                dt = datetime.fromtimestamp(mktime(entry.published_parsed)).isoformat()
            else:
                dt = datetime.utcnow().isoformat()

            activite = {
                "depute_id": depute_trouve_id,
                "date_publication": dt,
                "type_activite": source["type"],
                "titre": titre,
                "resume_ia": resume[:400] + "..." if len(resume) > 400 else resume,
                "lieu": lieu_trouve,
                "source_url": lien
            }

            try:
                supabase.table("activites").upsert(activite, on_conflict="source_url", ignore_duplicates=True).execute()
            except Exception as e:
                print(f"Erreur sur {lien}: {e}")

# 3. Exporter les 100 dernières activités dans un fichier local donnees.json pour le site web
res_act = supabase.table("activites").select("*, deputes(nom_complet, circonscription, parti, role)").order("date_publication", desc=True).limit(100).execute()

with open("donnees.json", "w", encoding="utf-8") as f:
    json.dump(res_act.data or [], f, ensure_ascii=False, indent=2)

print("Fichier donnees.json mis à jour avec succès !")
