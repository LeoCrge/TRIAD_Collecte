import os
import re
import warnings
import requests
import pandas as pd
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from datetime import datetime
from bs4 import BeautifulSoup, XMLParsedAsHTMLWarning
from config import ACTIVE, OUTPUT_DIR

warnings.filterwarnings("ignore", category=XMLParsedAsHTMLWarning)

PREFIXE = ACTIVE["nom"].lower().replace(" ", "_")
OUTPUT_XLSX = os.path.join(OUTPUT_DIR, f"{PREFIXE}_registre_canaux.xlsx")
OUTPUT_CSV = os.path.join(OUTPUT_DIR, f"{PREFIXE}_registre_canaux.csv")
DATE_COLLECTE = datetime.now().strftime("%Y-%m-%d")

# Règles de détection et classification des canaux structurels (valables pour tout site corporate)
REGLES_CANAUX = [
    {
        "categorie": "annual_report",
        "sous_categorie": "Rapports annuels & financiers",
        "mots_cles": ["rapport-annuel", "annual-report", "resultats", "results", "documents-groupe", "investisseurs", "investors", "publications-financieres"]
    },
    {
        "categorie": "csr_report",
        "sous_categorie": "Rapports RSE & Climat",
        "mots_cles": ["rse", "csr", "durabilite", "sustainability", "climat", "climate", "esg", "impact", "engagement"]
    },
    {
        "categorie": "white_paper",
        "sous_categorie": "Études & Livres blancs",
        "mots_cles": ["etude", "etudes", "study", "studies", "livre-blanc", "white-paper", "research", "recherche", "observatoire"]
    },
    {
        "categorie": "press_release",
        "sous_categorie": "Communiqués & Espace Presse",
        "mots_cles": ["mediaroom", "presse", "press", "communique", "newsroom", "salle-de-presse"]
    },
    {
        "categorie": "newsletter",
        "sous_categorie": "Newsletters & Abonnements",
        "mots_cles": ["newsletter", "abonnement", "subscribe", "alerte"]
    },
    {
        "categorie": "podcast_video",
        "sous_categorie": "Podcasts, WebTV & Médias",
        "mots_cles": ["podcast", "webtv", "video", "videos", "mediatheque", "media-library"]
    },
    {
        "categorie": "social_hub",
        "sous_categorie": "Réseaux sociaux & Contacts",
        "mots_cles": ["reseaux-sociaux", "social-media", "suivez-nous", "follow-us", "contact"]
    },
    {
        "categorie": "news",
        "sous_categorie": "Rubriques Actualités & Mag",
        "mots_cles": ["actualite", "actualites", "news", "mag", "magazine", "blog", "dossiers", "stories"]
    }
]


def get_raw_sitemap_urls(sitemap_url):
    """Récupère toutes les URLs du sitemap (simple ou index)."""
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}
    try:
        resp = requests.get(sitemap_url, headers=headers, timeout=15)
        soup = BeautifulSoup(resp.text, "html.parser")
    except Exception as e:
        print(f"[!] Erreur lecture sitemap {sitemap_url} : {e}")
        return []

    sub_sitemaps = soup.find_all("sitemap")
    if sub_sitemaps:
        urls = []
        for sm in sub_sitemaps:
            loc = sm.find("loc").text.strip() if sm.find("loc") else ""
            if loc and (not ACTIVE["langue_url"] or ACTIVE["langue_url"] in loc or "sitemap" in loc):
                urls.extend(get_raw_sitemap_urls(loc))
        return list(set(urls))

    urls = []
    for url_tag in soup.find_all("url"):
        loc = url_tag.find("loc").text.strip() if url_tag.find("loc") else ""
        if loc:
            if ACTIVE["langue_url"] and ACTIVE["langue_url"] not in loc:
                continue
            urls.append(loc)
    return list(set(urls))


def est_page_structurelle_canal(url):
    """Distingue un canal (hub/rubrique) d'un article unitaire (asset éditorial)."""
    chemin = url.replace(ACTIVE["url_input"], "").strip("/")
    segments = [s for s in chemin.split("/") if s]

    if not segments:
        return False

    dernier_segment = segments[-1].lower()

    # Un article individuel a généralement un slug long (> 45 caractères ou > 5 tirets) ou une année précise
    if len(dernier_segment) > 45 or dernier_segment.count("-") >= 5:
        return False
    if re.search(r"20[1-2][0-9]", dernier_segment) and len(dernier_segment) > 25:
        return False
    # Exclure les fichiers directs (.pdf, .jpg)
    if "." in dernier_segment and not dernier_segment.endswith(".html"):
        return False

    return True


def classifier_canal(url):
    """Attribue la catégorie, sous-catégorie et un titre propre déduit de l'URL."""
    url_lower = url.lower()
    segments = [s for s in url.replace(ACTIVE["url_input"], "").strip("/").split("/") if s]
    slug_final = segments[-1] if segments else "accueil"
    titre_deduit = slug_final.replace("-", " ").capitalize()

    for regle in REGLES_CANAUX:
        if any(mot in url_lower for mot in regle["mots_cles"]):
            sous_cat = "Hub général" if len(segments) <= 2 else regle["sous_categorie"]
            return regle["categorie"], sous_cat, f"{titre_deduit} - {ACTIVE['nom']}"

    return None, None, None


def run_extract_canaux():
    print(f"1. Exploration du sitemap pour identifier les CANAUX de {ACTIVE['nom']}...")
    toutes_urls = get_raw_sitemap_urls(ACTIVE["sitemap_url"])
    print(f"   -> {len(toutes_urls)} URLs totales dans le sitemap.")

    canaux = []
    for url in sorted(toutes_urls):
        if not est_page_structurelle_canal(url):
            continue

        cat, sous_cat, titre = classifier_canal(url)
        if cat:
            canaux.append({
                "url_input": ACTIVE["url_input"],
                "url_source": url,
                "categorie": cat,
                "sous_categorie": sous_cat,
                "titre": titre,
                "source_decouverte": f"Sitemap {ACTIVE['url_input'].replace('https://', '')}",
                "date_collecte": DATE_COLLECTE
            })

    df_canaux = pd.DataFrame(canaux).drop_duplicates(subset=["url_source"])
    df_canaux = df_canaux.sort_values(by=["categorie", "url_source"]).reset_index(drop=True)

    # Sauvegarde CSV
    df_canaux.to_csv(OUTPUT_CSV, index=False, encoding="utf-8-sig")

    # Sauvegarde Excel formatée à l'identique de votre modèle
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Registre_Canaux"

    header_fill = PatternFill(start_color="1B4332", end_color="1B4332", fill_type="solid")
    header_font = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
    zebra_fill = PatternFill(start_color="F4F7F5", end_color="F4F7F5", fill_type="solid")
    white_fill = PatternFill(start_color="FFFFFF", end_color="FFFFFF", fill_type="solid")
    thin_border = Border(
        left=Side(style="thin", color="D9D9D9"), right=Side(style="thin", color="D9D9D9"),
        top=Side(style="thin", color="D9D9D9"), bottom=Side(style="thin", color="D9D9D9")
    )

    headers = list(df_canaux.columns)
    ws.append(headers)
    for c_idx in range(1, len(headers) + 1):
        cell = ws.cell(row=1, column=c_idx)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="left", vertical="center")
        cell.border = thin_border
    ws.row_dimensions[1].height = 24

    for r_idx, row in df_canaux.iterrows():
        excel_row = r_idx + 2
        fill = zebra_fill if excel_row % 2 == 0 else white_fill
        for c_idx, col_name in enumerate(headers, start=1):
            val = row[col_name]
            cell = ws.cell(row=excel_row, column=c_idx, value=val)
            cell.fill = fill
            cell.border = thin_border
            if col_name in ("url_input", "url_source") and isinstance(val, str) and val.startswith("http"):
                cell.font = Font(name="Calibri", size=10, color="0563C1", underline="single")
                cell.hyperlink = val
            else:
                cell.font = Font(name="Calibri", size=10, color="1F1F1F")
            cell.alignment = Alignment(vertical="center")
        ws.row_dimensions[excel_row].height = 20

    ws.freeze_panes = "A2"
    ws.auto_filter.ref = f"A1:G{len(df_canaux) + 1}"
    widths = {"A": 26, "B": 58, "C": 18, "D": 28, "E": 42, "F": 28, "G": 14}
    for col_l, w in widths.items():
        ws.column_dimensions[col_l].width = w

    wb.save(OUTPUT_XLSX)
    print(f"\nTerminé ! {len(df_canaux)} canaux structurels identifiés :")
    print(df_canaux["categorie"].value_counts().to_string())
    print(f"\nFichiers générés :\n- {OUTPUT_XLSX}\n- {OUTPUT_CSV}")


if __name__ == "__main__":
    run_extract_canaux()