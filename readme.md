# TRIAD Web Collector

Pipeline Python modulaire et généralisable de collecte d'intelligence corporate (gouvernance, entités mondiales, canaux éditoriaux, articles HTML/PDF, comptes réseaux sociaux et partenaires/personnalités cités).

---

## Architecture du projet

Le projet sépare les paramètres propres à chaque entreprise (`config.py`) du moteur générique d'extraction et d'analyse :

```text
TRIAD_collector/
├── config.py                       # Fichier maître : entreprise cible, URLs, mots-clés et dirigeants internes
├── 1_collect_gouvernance.py        # Étape 1 : Extraction Gouvernance (CA, Comex/Codir) & Entités mondiales
├── 2a_collect_registre_canaux.py   # Étape 2a : Cartographie et classification des canaux éditoriaux (hubs)
├── 2b_collect_assets_editoriaux.py # Étape 2b : Aspiration du texte des articles HTML et communiqués PDF
├── collect_social_links.py         # Optionnel : Détection des comptes réseaux sociaux officiels référencés
├── 3_extract_citations.py          # Étape 3 : Analyse NLP (spaCy), filtrage et exports Excel finaux
├── README.md                       # Documentation du projet
└── data/
    ├── axa/                        # Livrables générés pour AXA
    └── bnp/                        # Livrables générés pour BNP Paribas
```

---

## Prérequis et installation

### 1. Environnement
* **Python 3.10+**
* **Google Chrome** installé sur le poste (utilisé en mode headless par Playwright pour contourner les protections anti-bot).

### 2. Installation des dépendances
Exécuter la commande suivante dans le terminal de votre environnement virtuel :

```bash
python -m pip install playwright beautifulsoup4 lxml requests pandas trafilatura pypdf openpyxl spacy
python -m spacy download fr_core_news_lg
```

---

## Mode opératoire

### Étape 0 : Sélectionner l'entreprise cible
Ouvrir `config.py` et définir la variable `CIBLE` :

```python
CIBLE = "AXA"  # ou "BNP"
```

Tous les fichiers de sortie seront automatiquement enregistrés dans le répertoire `data/<entreprise>/`.

---

### Étape 1 : Collecter la Gouvernance et les Entités
```bash
python 1_collect_gouvernance.py
```
* **Sorties :** `<entreprise>_comité_de_direction_raw.txt`, `<entreprise>_conseil_d_administration_raw.txt`, `<entreprise>_entites_raw.txt`.
* **Rôle :** Extrait le DOM complet des instances dirigeantes et des filiales/implantations. Ces fichiers alimentent automatiquement la liste d'exclusion interne de l'étape 3 afin d'éviter que les dirigeants ou filiales du groupe étudié ne soient remontés comme des partenaires externes.

---

### Étape 2a : Cartographier le Registre des canaux
```bash
python 2a_collect_registre_canaux.py
```
* **Sorties :** `<entreprise>_registre_canaux.xlsx` et `<entreprise>_registre_canaux.csv`.
* **Rôle :** Explore le sitemap XML (simple ou index), écarte les articles unitaires et classe les hubs structurels par typologie (`news`, `press_release`, `annual_report`, `csr_report`, `white_paper`, `newsletter`, `podcast_video`, `social_hub`).

---

### Étape 2b : Aspirer les Assets éditoriaux (HTML & PDF)
```bash
python 2b_collect_assets_editoriaux.py
```
* **Sortie :** `<entreprise>_registre_assets_editoriaux.csv`.
* **Fonctionnement :**
  * Récupère les articles et communiqués HTML depuis le sitemap ainsi que les communiqués PDF hébergés sur les pages presse/mediaroom.
  * Sauvegarde par lots de 10 lignes et effectue une rotation préventive de session Chrome toutes les 150 pages.
  * **Reprise automatique :** En cas d'interruption, relancer simplement le script ; les URLs déjà présentes dans le CSV sont ignorées.

---

### Étape 3 : Extraire et nettoyer les partenaires et citations
```bash
python 3_extract_citations.py
```
* **Sorties :**
  * `<entreprise>_toutes_occurrences_citations.xlsx` : **1 ligne par citation** (`Nom`, `Citations`, `Liens`, `Titre_Article`, `Type`).
  * `<entreprise>_registre_partenaires_uniques.xlsx` : Synthèse dédupliquée triée par nombre d'articles.
* **Fonctionnement :**
  * Applique la reconnaissance d'entités nommées (`spaCy` `PER` et `ORG`) sur l'ensemble des textes HTML et PDF collectés.
  * Applique un filtrage strict cloisonné : seuls les dirigeants et filiales de l'entreprise active sont exclus (les dirigeants d'autres groupes cités sont conservés comme signaux externes).
  * Ne retient que les entités citées dans au moins 2 documents distincts (`SEUIL_MIN_ARTICLES = 2`).

---

### Optionnel : Comptes réseaux sociaux officiels
```bash
python collect_social_links.py
```
* **Sortie :** `<entreprise>_comptes_sociaux.csv`.
* **Rôle :** Scanne la page d'accueil, la page entités et les éventuelles pages dédiées (*Réseaux sociaux*, *Suivez-nous*, *Mediaroom*) pour extraire les liens vers les profils officiels (LinkedIn, X, YouTube, Instagram, Facebook, TikTok) en excluant les boutons de partage.

---

## Ajouter une nouvelle entreprise

1. **Identifier les points d'entrée du site cible :**
   * URL racine et URL du `sitemap.xml` (vérifier `/robots.txt` si nécessaire).
   * Motifs d'URL des rubriques éditoriales (`/fr/presse/`, `/actualites/`, etc.) et préfixe de langue (`/fr/`).
   * URLs des pages de gouvernance (Conseil d'administration, Comex) et des implantations mondiales.
2. **Ajouter un bloc dans `config.py` :**

```python
"NOUVELLE_ENTREPRISE": {
    "nom": "Nom Groupe",
    "url_input": "https://www.exemple.com",
    "sitemap_url": "https://www.exemple.com/sitemap.xml",
    "langue_url": "/fr/",
    "motifs_inclus": ["/presse/", "/actualites/"],
    "urls_gouvernance": [
        ("Gouvernance", "https://www.exemple.com/fr/gouvernance")
    ],
    "url_entites": "https://www.exemple.com/fr/implantations",
    "mots_cles_internes": ["nom groupe", "marque1", "filiale2"],
    "dirigeants_internes": ["prenom nom dg", "prenom nom president"]
}
```

3. **Tester avant la collecte complète :** Dans `2b_collect_assets_editoriaux.py`, passer temporairement `LIMITE_TEST = 15` pour valider l'extraction HTML/PDF, puis remettre `LIMITE_TEST = None`.

---

## Dépannage rapide

| Symptôme | Cause | Solution |
| :--- | :--- | :--- |
| `FeatureNotFound: xml` | Librairie `lxml` absente de l'environnement virtuel. | Exécuter `python -m pip install lxml`. |
| `EmptyDataError` sur un CSV | Fichier CSV vide (0 octet) créé lors d'un test interrompu. | Supprimer le fichier CSV vide dans `data/<entreprise>/` et relancer le script. |
| Blocage anti-bot (`Access Denied`) | Limite de requêtes atteinte sur le pare-feu du site. | Le script attend automatiquement 2 minutes et renouvelle sa session Chrome. Augmenter `time.sleep` si nécessaire. |
| Faible volume d'articles sur un groupe | Communiqués publiés uniquement en PDF hors sitemap. | Vérifier que `pypdf` est installé et ajouter l'URL exacte de la salle de presse dans `hubs_a_scanner` (`2b_collect_assets_editoriaux.py`). |
