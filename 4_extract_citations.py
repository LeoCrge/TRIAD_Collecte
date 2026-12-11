import os
import re
import glob
import spacy
from spacy.cli import download
import pandas as pd
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from config import ACTIVE, OUTPUT_DIR

# --- CONFIGURATION ---
PREFIXE = ACTIVE["nom"].lower().replace(" ", "_")
INPUT_ASSETS_CSV = os.path.join(OUTPUT_DIR, f"{PREFIXE}_registre_assets_editoriaux.csv")
OUTPUT_OCCURRENCES_XLSX = os.path.join(OUTPUT_DIR, f"{PREFIXE}_toutes_occurrences_citations.xlsx")
OUTPUT_UNIQUES_XLSX = os.path.join(OUTPUT_DIR, f"{PREFIXE}_registre_partenaires_uniques.xlsx")
SEUIL_MIN_ARTICLES = 2

# Vocabulaire générique corporate / financier / presse commun à toutes les entreprises
EXCLUSIONS_GENERIQUES = {
    "banque", "banques", "assurance", "assurances", "assureur", "assureurs",
    "groupe", "groupes", "filiale", "filiales", "fonds", "prix", "lab",
    "sponsor", "sponsors", "cinéma", "tennis", "handicap", "environnement",
    "solidaire", "solidarité", "investir", "accompagner", "responsable",
    "présidente", "président", "directeur", "directrice", "télévision",
    "open", "masters", "cup", "showdown", "diversité", "développement",
    "intelligence artificielle", "sustainability", "tech", "retail",
    "private equity", "fintech", "insurtech", "ess", "rse", "esg",
    "ia", "ai", "it", "rh", "imf", "pme", "eti", "tpe", "ong", "etf",
    "bce", "acpr", "amf", "cac", "emea", "apac", "crd4", "cis",
    "assemblée générale", "conseil d'administration", "comité exécutif",
    "comité de direction", "président-directeur général", "co-ceo", "coo", "ceo", "cfo",
    "linkedin", "twitter", "facebook", "youtube", "instagram", "snapchat",
    "accord de paris", "union européenne", "commission européenne",
    "nations unies", "onu", "banque mondiale", "ocde", "giec", "aie",
    "ressources humaines", "inspection générale", "corporate banking",
    "asset management", "wealth management", "real estate", "cash management",
    "the banker", "euromoney", "autorité des marchés financiers", "ministère de l’économie" , "comité"
}

MOTS_DEBUT_INTERDITS = (
    "directeur ", "directrice ", "président ", "présidente ",
    "responsable ", "pôle ", "groupe ", "banque ", "assurance "
)


def normalize_key(text):
    s = str(text).strip().lower().replace("-", " ").replace("’", "'")
    s = s.strip(" .,;:!?\"'()[]«»-")
    return re.sub(r"\s+", " ", s)


def clean_text(text):
    return " ".join(str(text).split()).strip(" .,;:!?\"'()[]«»-")


def load_spacy_model(model_name="fr_core_news_lg"):
    try:
        nlp = spacy.load(model_name)
    except OSError:
        print(f"Téléchargement du modèle '{model_name}'...")
        download(model_name)
        nlp = spacy.load(model_name)
    nlp.select_pipes(enable=["tok2vec", "ner"])
    nlp.add_pipe("sentencizer")
    return nlp


def charger_exclusions_dynamiques(nlp, output_dir):
    """Charge uniquement les exclusions génériques + les dirigeants/filiales de l'entreprise ACTIVE."""
    exclusions = set(EXCLUSIONS_GENERIQUES)

    # 1. Dirigeants déclarés dans config.py pour l'entreprise active uniquement
    for d in ACTIVE.get("dirigeants_internes", []):
        exclusions.add(normalize_key(d))

    # 2. Lecture automatique des fichiers *_raw*.txt du dossier de l'entreprise active
    fichiers_raw = glob.glob(os.path.join(output_dir, "*_raw*.txt"))
    for filepath in fichiers_raw:
        try:
            with open(filepath, "r", encoding="utf-8") as f:
                contenu = f.read()
            doc_raw = nlp(contenu)
            for ent in doc_raw.ents:
                if ent.label_ in ("PER", "ORG"):
                    k = normalize_key(ent.text)
                    if len(k) > 3:
                        exclusions.add(k)
        except Exception as e:
            print(f"   [!] Lecture exclusion ignorée sur {filepath} : {e}")

    print(f"   -> {len(exclusions)} exclusions chargées spécifiquement pour {ACTIVE['nom']}.")
    return exclusions


def is_valid_entity(norm_name, exclusions_completes, mots_internes):
    if len(norm_name) < 3:
        return False
    if norm_name in exclusions_completes:
        return False
    if any(mot in norm_name for mot in mots_internes):
        return False
    if not any(c.isalpha() for c in norm_name):
        return False
    if norm_name.startswith(MOTS_DEBUT_INTERDITS):
        return False
    return True


def export_styled_excel(df, filepath, sheet_name, col_widths, link_col=None, wrap_col=None):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = sheet_name

    header_fill = PatternFill(start_color="1B4332", end_color="1B4332", fill_type="solid")
    header_font = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
    zebra_fill = PatternFill(start_color="F4F7F5", end_color="F4F7F5", fill_type="solid")
    white_fill = PatternFill(start_color="FFFFFF", end_color="FFFFFF", fill_type="solid")
    thin_border = Border(
        left=Side(style="thin", color="D9D9D9"), right=Side(style="thin", color="D9D9D9"),
        top=Side(style="thin", color="D9D9D9"), bottom=Side(style="thin", color="D9D9D9")
    )

    headers = list(df.columns)
    ws.append(headers)
    for c_idx in range(1, len(headers) + 1):
        cell = ws.cell(row=1, column=c_idx)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="left", vertical="center")
        cell.border = thin_border
    ws.row_dimensions[1].height = 25

    for r_idx, row in df.iterrows():
        excel_row = r_idx + 2
        fill = zebra_fill if excel_row % 2 == 0 else white_fill
        for c_idx, col_name in enumerate(headers, start=1):
            val = row[col_name]
            cell = ws.cell(row=excel_row, column=c_idx, value=val)
            cell.fill = fill
            cell.border = thin_border

            if c_idx == 1:
                cell.font = Font(name="Calibri", size=10, bold=True, color="1F1F1F")
                cell.alignment = Alignment(vertical="center")
            elif col_name == wrap_col:
                cell.font = Font(name="Calibri", size=10, color="1F1F1F")
                cell.alignment = Alignment(vertical="center", wrap_text=True)
            elif col_name == link_col and isinstance(val, str) and val.startswith("http"):
                cell.font = Font(name="Calibri", size=10, color="0563C1", underline="single")
                cell.hyperlink = val
                cell.alignment = Alignment(vertical="center")
            else:
                cell.font = Font(name="Calibri", size=10, color="1F1F1F")
                cell.alignment = Alignment(vertical="center")

        ws.row_dimensions[excel_row].height = 36 if wrap_col else 22

    ws.freeze_panes = "A2"
    ws.auto_filter.ref = f"A1:{openpyxl.utils.get_column_letter(len(headers))}{len(df) + 1}"
    for col_l, w in col_widths.items():
        ws.column_dimensions[col_l].width = w

    wb.save(filepath)


def run_all():
    if not os.path.exists(INPUT_ASSETS_CSV):
        print(f"[!] Fichier introuvable : {INPUT_ASSETS_CSV}. Lancez d'abord le script de collecte des articles.")
        return

    print(f"1. Initialisation NLP et des exclusions pour {ACTIVE['nom']}...")
    nlp = load_spacy_model("fr_core_news_lg")
    mots_internes = [m.lower() for m in ACTIVE.get("mots_cles_internes", [])]
    exclusions_completes = charger_exclusions_dynamiques(nlp, OUTPUT_DIR)

    print(f"2. Lecture de {INPUT_ASSETS_CSV}...")
    df_articles = pd.read_csv(INPUT_ASSETS_CSV).dropna(subset=["contenu"])
    textes = df_articles["contenu"].astype(str).tolist()
    urls = df_articles["url_asset"].fillna("").tolist()
    titres = df_articles["titre"].fillna("").tolist()
    print(f"   -> {len(df_articles)} articles à analyser.")

    print("3. Extraction des noms propres et citations...")
    raw_mentions = []
    for idx, doc in enumerate(nlp.pipe(textes, batch_size=32)):
        url_asset = urls[idx]
        titre_asset = titres[idx]

        for ent in doc.ents:
            if ent.label_ in ("PER", "ORG"):
                nom_propre = clean_text(ent.text)
                norm_k = normalize_key(nom_propre)

                if not is_valid_entity(norm_k, exclusions_completes, mots_internes):
                    continue

                citation = clean_text(ent.sent.text)
                raw_mentions.append({
                    "norm_key": norm_k,
                    "Nom_Brut": nom_propre,
                    "Citations": citation,
                    "Liens": url_asset,
                    "Titre_Article": titre_asset,
                    "Type": "Personne" if ent.label_ == "PER" else "Entreprise / Organisation"
                })

        if (idx + 1) % 250 == 0:
            print(f"   -> {idx + 1}/{len(df_articles)} articles analysés...")

    if not raw_mentions:
        print("Aucune entité extraite.")
        return

    df_mentions = pd.DataFrame(raw_mentions)

    print("4. Normalisation canonique et filtrage par récurrence...")
    canon_map = (
        df_mentions.groupby(["norm_key", "Nom_Brut"])
        .size()
        .reset_index(name="cnt")
        .sort_values("cnt", ascending=False)
        .drop_duplicates("norm_key")
        .set_index("norm_key")["Nom_Brut"]
        .to_dict()
    )
    df_mentions["Nom"] = df_mentions["norm_key"].map(canon_map)
    df_mentions = df_mentions.drop_duplicates(subset=["Nom", "Liens", "Citations"])

    articles_par_nom = df_mentions.groupby("Nom")["Liens"].nunique()
    noms_retenus = articles_par_nom[articles_par_nom >= SEUIL_MIN_ARTICLES].index
    df_final = df_mentions[df_mentions["Nom"].isin(noms_retenus)].copy()

    total_mentions_par_nom = df_final["Nom"].value_counts()
    df_final["freq"] = df_final["Nom"].map(total_mentions_par_nom)
    df_final = df_final.sort_values(by=["freq", "Nom", "Liens"], ascending=[False, True, True])

    print("5. Export des classeurs Excel...")
    # Export 1 : Toutes les occurrences (1 ligne par citation)
    df_occ = df_final[["Nom", "Citations", "Liens", "Titre_Article", "Type"]].reset_index(drop=True)
    export_styled_excel(
        df_occ, OUTPUT_OCCURRENCES_XLSX, "Toutes_Citations",
        {"A": 32, "B": 85, "C": 55, "D": 45, "E": 24},
        link_col="Liens", wrap_col="Citations"
    )

    # Export 2 : Synthèse des acteurs uniques
    df_uniq = (
        df_final.groupby(["Nom", "Type"], as_index=False)
        .agg(
            Nb_Mentions=("Citations", "count"),
            Nb_Articles=("Liens", "nunique"),
            Exemple_Citation=("Citations", "first"),
            Exemple_Lien=("Liens", "first")
        )
        .sort_values(by="Nb_Articles", ascending=False)
        .reset_index(drop=True)
    )
    export_styled_excel(
        df_uniq, OUTPUT_UNIQUES_XLSX, "Acteurs_Uniques",
        {"A": 32, "B": 24, "C": 15, "D": 15, "E": 80, "F": 55},
        link_col="Exemple_Lien", wrap_col="Exemple_Citation"
    )

    print(f"\nAnalyse terminée avec succès !")
    print(f"- Toutes les citations : {len(df_occ)} lignes -> {OUTPUT_OCCURRENCES_XLSX}")
    print(f"- Acteurs uniques      : {len(df_uniq)} lignes -> {OUTPUT_UNIQUES_XLSX}")


if __name__ == "__main__":
    run_all()