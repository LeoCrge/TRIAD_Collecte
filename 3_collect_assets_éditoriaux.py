import os
import time
import random
import warnings
import requests
import pandas as pd
import trafilatura
from datetime import datetime
from bs4 import BeautifulSoup, XMLParsedAsHTMLWarning
from playwright.sync_api import sync_playwright
from config import ACTIVE, OUTPUT_DIR

warnings.filterwarnings("ignore", category=XMLParsedAsHTMLWarning)

# --- CONFIGURATION ---
PREFIXE = ACTIVE["nom"].lower().replace(" ", "_")
OUTPUT_CSV = os.path.join(OUTPUT_DIR, f"{PREFIXE}_registre_assets_editoriaux.csv")
DATE_COLLECTE = datetime.now().strftime("%Y-%m-%d")

TAILLE_SESSION = 150
LIMITE_TEST = None  # Passez à 15 pour un premier test rapide, puis laissez à None


def get_all_sitemap_urls(sitemap_url):
    """Gère automatiquement un sitemap simple OU un sitemap index récursif."""
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}
    try:
        resp = requests.get(sitemap_url, headers=headers, timeout=15)
        soup = BeautifulSoup(resp.text, "html.parser")
    except Exception as e:
        print(f"   [!] Erreur lecture sitemap {sitemap_url} : {e}")
        return []

    sub_sitemaps = soup.find_all("sitemap")
    if sub_sitemaps:
        all_urls = []
        for sm in sub_sitemaps:
            loc = sm.find("loc").text.strip() if sm.find("loc") else ""
            if loc and (not ACTIVE["langue_url"] or ACTIVE["langue_url"] in loc or "sitemap" in loc):
                print(f"   Exploration sous-sitemap : {loc}")
                all_urls.extend(get_all_sitemap_urls(loc))
        return all_urls

    urls_trouvees = []
    for url_tag in soup.find_all("url"):
        loc = url_tag.find("loc").text.strip() if url_tag.find("loc") else ""
        lastmod = url_tag.find("lastmod").text.strip() if url_tag.find("lastmod") else ""

        if ACTIVE["langue_url"] and ACTIVE["langue_url"] not in loc:
            continue

        if any(motif in loc for motif in ACTIVE["motifs_inclus"]):
            categorie = "communique_de_presse" if "communique" in loc or "presse" in loc else "actualite"
            urls_trouvees.append({
                "url_asset": loc,
                "url_source": ACTIVE["url_input"],
                "categorie": categorie,
                "date_sitemap": lastmod
            })

    return urls_trouvees


def create_fresh_context(browser):
    context = browser.new_context(
        user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
        viewport={"width": 1920, "height": 1080}
    )
    page = context.new_page()
    page.add_init_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined})")
    return context, page


def run_pipeline():
    print(f"1. Lecture et filtrage du sitemap pour {ACTIVE['nom']}...")
    cibles = get_all_sitemap_urls(ACTIVE["sitemap_url"])
    # Déduplication au cas où plusieurs sous-sitemaps référencent la même URL
    cibles = list({c["url_asset"]: c for c in cibles}.values())
    print(f"   -> {len(cibles)} assets éditoriaux identifiés dans le sitemap.")

    deja_collectes = set()
    if os.path.exists(OUTPUT_CSV) and os.path.getsize(OUTPUT_CSV) > 0:
        df_existant = pd.read_csv(OUTPUT_CSV)
        deja_collectes = set(df_existant["url_asset"].tolist())
        print(f"   -> {len(deja_collectes)} URLs déjà extraites ignorées.")

    a_traiter = [c for c in cibles if c["url_asset"] not in deja_collectes]
    if LIMITE_TEST:
        a_traiter = a_traiter[:LIMITE_TEST]

    if not a_traiter:
        print("Aucune nouvelle URL à traiter.")
        return

    print(f"2. Extraction en arrière-plan sur {len(a_traiter)} URLs...")
    batch = []

    with sync_playwright() as p:
        browser = p.chromium.launch(
            channel="chrome",
            headless=True,
            args=["--headless=new", "--disable-blink-features=AutomationControlled"]
        )
        context, page = create_fresh_context(browser)

        for idx, item in enumerate(a_traiter, start=1):
            if idx > 1 and (idx - 1) % TAILLE_SESSION == 0:
                print("   [INFO] Rotation préventive de la session Chrome...")
                context.close()
                time.sleep(8)
                context, page = create_fresh_context(browser)

            url = item["url_asset"]

            try:
                page.goto(url, wait_until="domcontentloaded", timeout=25000)
                time.sleep(random.uniform(1.8, 3.2))
                html = page.content()

                if "Access Denied" in html or "Attention Required!" in html:
                    print(f"[{idx}/{len(a_traiter)}] [!] Blocage anti-bot. Pause 2 min et nouvelle session...")
                    context.close()
                    time.sleep(120)
                    context, page = create_fresh_context(browser)
                    continue

                doc = trafilatura.bare_extraction(
                    html,
                    include_comments=False,
                    include_tables=True,
                    with_metadata=True
                )

                texte = doc.get("text") if isinstance(doc, dict) else getattr(doc, "text", None)
                titre = doc.get("title") if isinstance(doc, dict) else getattr(doc, "title", "")
                date_pub = doc.get("date") if isinstance(doc, dict) else getattr(doc, "date", None)

                if texte:
                    batch.append({
                        "url_input": ACTIVE["url_input"],
                        "url_source": item["url_source"],
                        "url_asset": url,
                        "categorie": item["categorie"],
                        "titre": titre or "",
                        "contenu": texte,
                        "date_publication": date_pub or item["date_sitemap"],
                        "date_collecte": DATE_COLLECTE
                    })
                    print(f"[{idx}/{len(a_traiter)}] [OK] {(titre or '')[:55]}...")
                else:
                    print(f"[{idx}/{len(a_traiter)}] [!] Texte vide : {url}")

            except Exception as e:
                print(f"[{idx}/{len(a_traiter)}] [!] Erreur : {e}")

            if len(batch) >= 10:
                df_batch = pd.DataFrame(batch)
                header = not os.path.exists(OUTPUT_CSV) or os.path.getsize(OUTPUT_CSV) == 0
                df_batch.to_csv(OUTPUT_CSV, mode="a", header=header, index=False, encoding="utf-8-sig")
                batch = []

        context.close()
        browser.close()

    if batch:
        df_batch = pd.DataFrame(batch)
        header = not os.path.exists(OUTPUT_CSV) or os.path.getsize(OUTPUT_CSV) == 0
        df_batch.to_csv(OUTPUT_CSV, mode="a", header=header, index=False, encoding="utf-8-sig")

    print(f"Collecte terminée ! Fichier sauvegardé : {OUTPUT_CSV}")


if __name__ == "__main__":
    run_pipeline()