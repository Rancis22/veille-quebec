import os
import re
import html
import json
import httpx
import feedparser
from datetime import datetime, timezone
from time import mktime
from supabase import create_client

url = os.environ.get("SUPABASE_URL")
key = os.environ.get("SUPABASE_KEY")
supabase = create_client(url, key)

# 1. Charger la liste des 127 députés
res = supabase.table("deputes").select("id, nom_complet, circonscription, parti, role").execute()
deputes = res.data or []
print(f"Députés chargés : {len(deputes)}")

def nettoyer_html(texte):
    if not texte:
        return ""
    sans_html = re.sub(r'<[^<]+?>', ' ', texte)
    decode = html.unescape(sans_html)
    return " ".join(decode.split()).strip()

def tronquer_propre(texte, max_len=350):
    if len(texte) <= max_len:
        return texte
    return texte[:max_len].rsplit(" ", 1)[0] + "..."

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

# 2A. Sources officielles (Gouvernement & Assemblée nationale)
url_qc = "https://quebec.ca" + "/fil-de-presse.rss"
url_assnat = "https://assnat.qc.ca" + "/fr/actualites-salle-presse/nouvelles/index.html?format=rss"

flux_sources = [
    {
        "url": url_qc,
        "type": "Communiqué & Point de presse",
        "exiger_depute": True,
        "depute_force": None
    },
    {
        "url": url_assnat,
        "type": "Assemblée nationale",
        "exiger_depute": False,
        "depute_force": None
    }
]

# 2B. Exemple pour ajouter les flux RSS sociaux (X via xcancel/Nitter, Bluesky, FetchRSS)
# Remplace les exemples ci-dessous par les vrais comptes des députés
flux_sociaux = [
    # {"nom_depute": "Paul St-Pierre Plamondon", "url": "https://xcancel.com", "reseau": "X (Twitter)"},
    # {"nom_depute": "Gabriel Nadeau-Dubois", "url": "https://bsky.app", "reseau": "Bluesky"},
]

for item in flux_sociaux:
    dep_trouve = next((d["id"] for d in deputes if item["nom_depute"].lower() in d["nom_complet"].lower()), None)
    flux_sources.append({
        "url": item["url"],
        "type": f"Réseaux sociaux • {item['reseau']}",
        "exiger_depute": False,
        "depute_force": dep_trouve
    })

headers_browser = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36",
    "Accept": "application/rss+xml, application/atom+xml, application/xml, text/xml, */*"
}

for source in flux_sources:
    try:
        resp = httpx.get(source["url"], headers=headers_browser, follow_redirects=True, timeout=15.0)
        print(f"Flux '{source['type']}' -> Statut HTTP {resp.status_code}")
        if resp.status_code == 200 and len(resp.content) > 100:
            feed = feedparser.parse(resp.content)
            print(f"  Entrées trouvées : {len(feed.entries)}")
            for entry in feed.entries[:30]:
                titre = nettoyer_html(entry.get("title", ""))
                
                # Correction du [0] sur entry.content
                contenu_brut = ""
                if "content" in entry and len(entry.content) > 0:
                    contenu_brut = entry.content[0].get("value", "")
                else:
                    contenu_brut = entry.get("summary", entry.get("description", ""))
                
                resume = nettoyer_html(contenu_brut)
                lien = entry.get("link", "").strip()
                if not titre or not lien:
                    continue

                texte_complet = f"{titre} {resume}".lower()
                
                if source["depute_force"]:
                    dep_id = source["depute_force"]
                    lieu = next((d["circonscription"] for d in deputes if d["id"] == dep_id), None)
                else:
                    dep_id, lieu = associer_depute(texte_complet)

                if source["exiger_depute"] and dep_id is None:
                    continue

                if hasattr(entry, "published_parsed") and entry.published_parsed:
                    dt = datetime.fromtimestamp(mktime(entry.published_parsed), tz=timezone.utc).isoformat()
                elif hasattr(entry, "updated_parsed") and entry.updated_parsed:
                    dt = datetime.fromtimestamp(mktime(entry.updated_parsed), tz=timezone.utc).isoformat()
                else:
                    dt = datetime.now(timezone.utc).isoformat()

                activite = {
                    "depute_id": dep_id,
                    "date_publication": dt,
                    "type_activite": source["type"],
                    "titre": titre,
                    "resume_ia": tronquer_propre(resume, 350),
                    "lieu": lieu,
                    "source_url": lien
                }
                try:
                    supabase.table("activites").upsert(activite, on_conflict="source_url", ignore_duplicates=False).execute()
                except Exception as e:
                    print(f"  Erreur Supabase : {e}")
    except Exception as e:
        print(f"Erreur sur '{source['type']}' : {e}")

# 3. Exporter les 100 dernières activités dans donnees.json
res_act = supabase.table("activites").select("*, deputes(nom_complet, circonscription, parti, role)").order("date_publication", desc=True).limit(100).execute()
donnees_export = res_act.data or []

with open("donnees.json", "w", encoding="utf-8") as f:
    json.dump(donnees_export, f, ensure_ascii=False, indent=2)

print(f"SUCCÈS ! {len(donnees_export)} activités exportées dans donnees.json.")
