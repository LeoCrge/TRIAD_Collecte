import os

CIBLE = "AXA"

CONFIGS = {
    "AXA": {
        "nom": "AXA",
        "url_input": "https://www.axa.com",
        "sitemap_url": "https://www.axa.com/sitemap.xml",
        "langue_url": "/fr/",
        "motifs_inclus": [
            "/communiques-de-presse/",
            "/actualites/",
            "/presse/",
            "/mag/"
        ],
        "urls_gouvernance": [
            ("Comité de Direction", "https://www.axa.com/fr/a-propos-d-axa/membres-comite-direction"),
            ("Conseil d'Administration", "https://www.axa.com/fr/a-propos-d-axa/membres-conseil-administration")
        ],
        "url_entites": "https://www.axa.com/fr/a-propos-d-axa/axa-dans-le-monde",
        "mots_cles_internes": [
            "axa", "buberl", "gosset-grainville", "gosset grainville",
            "direct assurance", "direct seguros", "yuzzu",
            "mutuelle saint-christophe", "mutuelle saint christophe",
            "quixa", "moja", "swiftcover", "bharti axa", "krungthai",
            "icbc", "atout coeur", "atout cœur", "essentiall", "gie axa",
            "atlas of new futures", "inside the corner office", "unlock the future"
        ],
        "dirigeants_internes": [
            "thomas buberl", "george stansfield", "guillaume borie", "helen browne",
            "matthieu caillat", "patrick cohen", "ulrike decoene", "hassan el-shabrawishi",
            "françoise gilles", "scott gunter", "mathieu godart", "alban de mailly nesle",
            "astrid panosyan-bouvet", "karima silvent", "anu venkataraman",
            "antoine gosset-grainville", "martine bièvre", "philomena colatrella",
            "bettina cramm", "clotilde delbos", "guillaume faury", "ramon fernandez",
            "gérald harlin", "angelien kemna", "rachel picard", "ewout steenbergen",
            "marie-france tschudin", "henri de castries", "denis duverne"
        ]
    },
    "BNP": {
        "nom": "BNP Paribas",
        "url_input": "https://group.bnpparibas",
        "sitemap_url": "https://group.bnpparibas/sitemap.xml",
        "langue_url": "",
        "motifs_inclus": [
            "/actualite/",
            "/communique-de-presse/"
        ],
        "urls_gouvernance": [
            ("Conseil d'administration", "https://group.bnpparibas/decouvrez-le-groupe/notre-gouvernance/conseil-dadministration"),
            ("Comité Exécutif", "https://group.bnpparibas/decouvrez-le-groupe/notre-gouvernance/direction-generale-et-comite-executif")
        ],
        "url_entites": "https://group.bnpparibas/decouvrez-le-groupe/bnp-paribas-dans-le-monde",
        "mots_cles_internes": [
            "bnp", "paribas", "fortis", "cardif", "arval", "cetelem",
            "hello bank", "nickel", "floa", "bgl", "bce", "bddf", "cpbs"
        ],
        "dirigeants_internes": [
            "jean-laurent bonnafé", "jean lemierre", "yann gérardin", "thierry laborde",
            "renaud dumora", "yannick jung", "olivier osty", "michael anseeuw",
            "marc camus", "elena goitini", "elise hermant", "pauline leclerc-glorieux",
            "isabelle loc", "stéphanie maarek", "lars machenil", "philippe maillard",
            "sandro pierri", "anne pointet", "frank roncey", "sarah roussel",
            "gilles zeitoun", "michel pébereau", "baudouin prot", "marie-claire capobianco",
            "antoine sire", "sofia merlo", "marguerite bérard", "laurence pessez"
        ]
    }
}

ACTIVE = CONFIGS[CIBLE]
OUTPUT_DIR = os.path.join("data", CIBLE.lower())
os.makedirs(OUTPUT_DIR, exist_ok=True)