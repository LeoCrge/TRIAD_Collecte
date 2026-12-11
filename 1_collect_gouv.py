import os
import time
from datetime import datetime
from bs4 import BeautifulSoup
from playwright.sync_api import sync_playwright
from config import ACTIVE, OUTPUT_DIR

PREFIXE = ACTIVE["nom"].lower().replace(" ", "_")
DATE_COLLECTE = datetime.now().strftime("%Y-%m-%d")


def fetch_full_dom_text(page, url):
    """Charge la page via Chrome, attend le rendu JS complet et extrait tout le texte visible du corps de page."""
    print(f"   Chargement complet de : {url}")
    page.goto(url, wait_until="networkidle", timeout=35000)
    time.sleep(3)

    # Fermer une éventuelle bannière cookies
    try:
        page.locator("button:has-text('Tout refuser'), button:has-text('Accepter'), button:has-text('Accept'), button:has-text('Reject')").first.click(timeout=2500)
        time.sleep(1)
    except Exception:
        pass

    # Défilement progressif par paliers pour forcer le chargement de toutes les cartes/trombinoscopes
    hauteur = page.evaluate("document.body.scrollHeight")
    for pos in range(0, hauteur + 800, 600):
        page.evaluate(f"window.scrollTo(0, {pos})")
        time.sleep(0.4)
    time.sleep(2)

    html = page.content()
    soup = BeautifulSoup(html, "html.parser")

    # Supprimer le bruit de navigation (header, footer, menus, scripts)
    for tag in soup(["script", "style", "noscript", "header", "footer", "nav"]):
        tag.decompose()

    # Cibler la zone principale (<main>) si elle existe, sinon tout le <body>
    zone_principale = soup.find("main") or soup.body or soup

    lignes_propres = []
    vus = set()

    # Extraction ordonnée de tous les blocs de texte, titres et noms sur les cartes
    for elem in zone_principale.find_all(["h1", "h2", "h3", "h4", "p", "li", "td", "th", "span", "a"]):
        # Ignorer les conteneurs parents qui englobent déjà des sous-blocs pour éviter les doublons
        if elem.find(["h1", "h2", "h3", "h4", "p", "li"]):
            continue

        texte = " ".join(elem.get_text(" ", strip=True).split())
        if len(texte) > 1 and texte not in vus:
            vus.add(texte)
            lignes_propres.append(texte)

    # Récupérer aussi les attributs 'alt' des images (souvent utilisés pour les portraits de dirigeants)
    for img in zone_principale.find_all("img", alt=True):
        alt_txt = " ".join(img["alt"].split()).strip()
        if len(alt_txt) > 3 and alt_txt not in vus:
            vus.add(alt_txt)
            lignes_propres.append(f"[Portrait] {alt_txt}")

    return "\n".join(lignes_propres)


def run_gouvernance_and_entites():
    print(f"1. Collecte complète Gouvernance & Entités pour {ACTIVE['nom']}...")

    with sync_playwright() as p:
        browser = p.chromium.launch(
            channel="chrome",
            headless=True,
            args=["--headless=new", "--disable-blink-features=AutomationControlled"]
        )
        context = browser.new_context(
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
            viewport={"width": 1920, "height": 1080}
        )
        page = context.new_page()
        page.add_init_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined})")

        # --- A. Extraction des pages de Gouvernance ---
        for label, url in ACTIVE.get("urls_gouvernance", []):
            slug = label.lower().replace(" ", "_").replace("'", "_")
            output_txt = os.path.join(OUTPUT_DIR, f"{PREFIXE}_{slug}_raw.txt")
            try:
                texte = fetch_full_dom_text(page, url)
                with open(output_txt, "w", encoding="utf-8") as f:
                    f.write(f"SOURCE : {url}\n")
                    f.write(f"DATE_COLLECTE : {DATE_COLLECTE}\n")
                    f.write("=" * 60 + "\n\n")
                    f.write(texte)
                print(f"   [OK] {label} sauvegardé ({len(texte)} caractères) -> {output_txt}")
            except Exception as e:
                print(f"   [!] Erreur sur {label} ({url}) : {e}")

        # --- B. Extraction de la page Entités / Implantations mondiales ---
        url_entites = ACTIVE.get("url_entites", "")
        if url_entites:
            output_entites_txt = os.path.join(OUTPUT_DIR, f"{PREFIXE}_entites_raw.txt")
            try:
                texte_entites = fetch_full_dom_text(page, url_entites)
                with open(output_entites_txt, "w", encoding="utf-8") as f:
                    f.write(f"SOURCE : {url_entites}\n")
                    f.write(f"DATE_COLLECTE : {DATE_COLLECTE}\n")
                    f.write("=" * 60 + "\n\n")
                    f.write(texte_entites)
                print(f"   [OK] Entités sauvegardées ({len(texte_entites)} caractères) -> {output_entites_txt}")
            except Exception as e:
                print(f"   [!] Erreur sur Entités ({url_entites}) : {e}")

        context.close()
        browser.close()

    print("\nCollecte Gouvernance & Entités terminée !")


if __name__ == "__main__":
    run_gouvernance_and_entites()