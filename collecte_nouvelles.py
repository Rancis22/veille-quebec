import os
import feedparser
from datetime import datetime
from time import mktime
from supabase import create_client

url = os.environ.get("SUPABASE_URL")
key = os.environ.get("SUPABASE_KEY")
supabase = create_client(url, key)

# 1. Charger la liste des 127 députés depuis Supabase
res = supabase.table("deputes").select("id, nom_complet, circonscription").execute()
deputes = res.data

# 2. Flux RSS officiels (Gouvernement du Québec et Assemblée nationale)
flux_rss = [
    {"url": "https://newswire.ca", "type": "Annonce / Communiqué"},
    {"url": "https://assnat.qc.ca", "type": "Assemblée nationale"}
]

nouvelles_ajoutees = 0

for source in flux_rss:
    feed = feedparser.parse(source["url"])
    for entry in feed.entries[:30]:
        titre = entry.get("title", "").strip()
        resume = entry.get("summary", "").strip()
        lien = entry.get("link", "").strip()
        texte_complet = f"{titre} {resume}".lower()

        # Vérifier si l'article concerne le gouvernement du Québec ou un député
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

        # Filtrer pour garder ce qui touche au Québec ou à un député identifié
        mots_cles_qc = ["québec", "ministre", "gouvernement", "assemblée nationale", "projet de loi"]
        if depute_trouve_id or any(mot in texte_complet for mot in mots_cles_qc):
            # Date de publication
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
                # ignore_duplicates=True évite les doublons grâce à source_url unique
                supabase.table("activites").upsert(activite, on_conflict="source_url", ignore_duplicates=True).execute()
                nouvelles_ajoutees += 1
            except Exception as e:
                print(f"Erreur sur {lien}: {e}")

print(f"Collecte terminée. {nouvelles_ajoutees} entrées traitées.")
