import os
import time
import requests
import pandas as pd
from datetime import datetime
from urllib.parse import urlparse
from bs4 import BeautifulSoup
from playwright.sync_api import sync_playwright
from config import ACTIVE, OUTPUT_DIR
import warnings
from bs4 import XMLParsedAsHTMLWarning
warnings.filterwarnings("ignore", category=XMLParsedAsHTMLWarning)

DATE_COLLECTE = datetime.now().strftime("%Y-%m-%d")

RESEAUX_SOCIAUX = {
    "linkedin.com": "LinkedIn",
    "twitter.com": "X (Twitter)",
    "x.com": "X (Twitter)",
    "youtube.com": "YouTube",
    "instagram.com": "Instagram",
    "facebook.com": "Facebook",
    "tiktok.com": "TikTok"
}

MOTIFS_PARTAGE_EXCLUS = [
    "/share", "/intent/", "sharer.php", "addtoany", "sharearticle"
]

MOTS_CLES_HUB_SOCIAL = [
    "reseaux-sociaux", "social-media", "social-wall",
    "suivez-nous", "follow-us", "mediaroom", "contacts"
]


def trouver_pages_sociales_sitemap(sitemap_url):
    """Repère dans le sitemap (ou sitemap index) les pages dédiées aux réseaux sociaux."""
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}
    try:
        resp = requests.get(sitemap_url, headers=headers, timeout=15)
        soup = BeautifulSoup(resp.text, "html.parser")
    except Exception as e:
        print(f"[!] Impossible de lire le sitemap {sitemap_url} : {e}")
        return []

    pages_hubs = []

    # Gestion des sous-sitemaps si sitemap index
    sub_sitemaps = soup.find_all("sitemap")
    if sub_sitemaps:
        for sm in sub_sitemaps:
            loc = sm.find("loc").text.strip() if sm.find("loc") else ""
            if loc and (not ACTIVE["langue_url"] or ACTIVE["langue_url"] in loc or "sitemap" in loc):
                pages_hubs.extend(trouver_pages_sociales_sitemap(loc))
        return list(set(pages_hubs))

    # Parcours des URLs standards
    for url_tag in soup.find_all("url"):
        loc = url_tag.find("loc").text.strip() if url_tag.find("loc") else ""
        if "/actualite/" in loc or "/communique-de-presse/" in loc or "/actualites/" in loc:
            continue
        if ACTIVE["langue_url"] and ACTIVE["langue_url"] not in loc:
            continue
        if any(mot in loc.lower() for mot in MOTS_CLES_HUB_SOCIAL):
            pages_hubs.append(loc)

    return list(set(pages_hubs))


def extract_social_accounts(urls_a_scanner):
    """Ouvre chaque page cible avec Chrome et extrait tous les liens officiels vers les réseaux sociaux."""
    comptes_trouves = {}

    with sync_playwright() as p:
        browser = p.chromium.launch(
            channel="chrome",
            headless=True,
            args=["--headless=new", "--disable-blink-features=AutomationControlled"]
        )
        context = browser.new_context(
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
        )
        page = context.new_page()
        page.add_init_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined})")

        for url_source in urls_a_scanner:
            print(f"Scan des réseaux sociaux sur : {url_source}")
            try:
                page.goto(url_source, wait_until="domcontentloaded", timeout=20000)
                time.sleep(3)
                soup = BeautifulSoup(page.content(), "html.parser")

                for a_tag in soup.find_all("a", href=True):
                    href = a_tag["href"].strip()
                    href_lower = href.lower()

                    if not href_lower.startswith("http"):
                        continue
                    if any(excl in href_lower for excl in MOTIFS_PARTAGE_EXCLUS):
                        continue

                    domaine = urlparse(href_lower).netloc.replace("www.", "")
                    for rs_domaine, rs_nom in RESEAUX_SOCIAUX.items():
                        if rs_domaine in domaine:
                            url_propre = href.split("?")[0].rstrip("/")
                            if url_propre not in comptes_trouves:
                                texte_lien = (
                                    " ".join(a_tag.get_text().split())
                                    or a_tag.get("aria-label", "")
                                    or a_tag.get("title", "")
                                )
                                comptes_trouves[url_propre] = {
                                    "url_input": ACTIVE["url_input"],
                                    "url_source": url_source,
                                    "url_compte": url_propre,
                                    "categorie": "compte_social_media",
                                    "plateforme": rs_nom,
                                    "libelle_detecte": texte_lien.strip(),
                                    "date_collecte": DATE_COLLECTE
                                }
            except Exception as e:
                print(f"   [!] Erreur sur {url_source} : {e}")

        browser.close()

    df = pd.DataFrame(list(comptes_trouves.values()))
    output_file = os.path.join(OUTPUT_DIR, f"{ACTIVE['nom'].lower().replace(' ', '_')}_comptes_sociaux.csv")
    df.to_csv(output_file, index=False, encoding="utf-8-sig")
    print(f"\nTerminé : {len(df)} comptes sociaux uniques sauvegardés dans {output_file}")


if __name__ == "__main__":
    print(f"1. Recherche des pages dédiées aux réseaux sociaux pour {ACTIVE['nom']}...")
    pages_hubs = trouver_pages_sociales_sitemap(ACTIVE["sitemap_url"])
    print(f"   -> {len(pages_hubs)} page(s) hub/contact détectée(s) dans le sitemap.")

    # Combinaison : page d'accueil + page entités + pages hubs trouvées dans le sitemap
    pages_cibles = list(dict.fromkeys([
        ACTIVE["url_input"],
        ACTIVE["url_entites"],
        *pages_hubs
    ]))

    print(f"2. Lancement du scan sur {len(pages_cibles)} page(s)...")
    extract_social_accounts(pages_cibles)