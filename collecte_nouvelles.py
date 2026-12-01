import os
import re
import json
import httpx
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
print(f"Députés chargés : {len(deputes)}")

# 2. Flux RSS officiels et médias québécois (testés avec httpx)
sources_rss = [
    {"url": "https://radio-canada.ca", "type": "Actualité Politique (Radio-Canada)"},
    {"url": "https://radio-canada.ca", "type": "Région Québec (Radio-Canada)"},
    {"url": "https://radio-canada.ca", "type": "Saguenay–Lac-Saint-Jean (Radio-Canada)"},
    {"url": "https://radio-canada.ca", "type": "Grands titres Québec (Radio-Canada)"},
    {"url": "https://newswire.ca", "type": "Communiqué Officiel (CNW)"}
]

def nettoyer_html(texte):
    return re.sub(r'<[^<]+?>', '', texte or '').strip()

for source in sources_rss:
    try:
        resp = httpx.get(
            source["url"],
            headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"},
            follow_redirects=True,
            timeout=15.0
        )
        resp.raise_for_status()
        feed = feedparser.parse(resp.content)
        print(f"Flux '{source['type']}' : {len(feed.entries)} articles trouvés")
    except Exception as e:
        print(f"Erreur téléchargement '{source['type']}' : {e}")
        continue

    for entry in feed.entries[:30]:
        titre = nettoyer_html(entry.get("title", ""))
        resume = nettoyer_html(entry.get("summary", entry.get("description", "")))
        lien = entry.get("link", "").strip()
        if not titre or not lien:
            continue

        texte_complet = f"{titre} {resume}".lower()

        # Associer automatiquement un des 127 députés ou une circonscription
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

        # Pour CNW (pancanadien), garder uniquement ce qui touche le Québec ou un député
        if "CNW" in source["type"]:
            mots_qc = ["québec", "ministre", "gouvernement", "assemblée nationale", "caq", "pq", "plq", "qs"]
            if not depute_trouve_id and not any(m in texte_complet for m in mots_qc):
                continue

        if hasattr(entry, "published_parsed") and entry.published_parsed:
            dt = datetime.fromtimestamp(mktime(entry.published_parsed)).isoformat()
        else:
            dt = datetime.utcnow().isoformat()

        activite = {
            "depute_id": depute_trouve_id,
            "date_publication": dt,
            "type_activite": source["type"],
            "titre": titre,
            "resume_ia": resume[:350] + "..." if len(resume) > 350 else resume,
            "lieu": lieu_trouve,
            "source_url": lien
        }

        try:
            supabase.table("activites").upsert(activite, on_conflict="source_url", ignore_duplicates=True).execute()
        except Exception as e:
            print(f"Erreur insertion : {e}")

# 3. Exporter les 100 dernières activités dans donnees.json
res_act = supabase.table("activites").select("*, deputes(nom_complet, circonscription, parti, role)").order("date_publication", desc=True).limit(100).execute()
donnees_export = res_act.data or []

with open("donnees.json", "w", encoding="utf-8") as f:
    json.dump(donnees_export, f, ensure_ascii=False, indent=2)

print(f"SUCCÈS ! {len(donnees_export)} activités exportées dans donnees.json.")
