#!/usr/bin/env python3
"""
scan_rgpd.py — Scanner statique de conformité RGPD / lois françaises.

Fait partie du skill `rgpd-conformite`. Aucune dépendance externe (stdlib uniquement).

Ce que le scanner détecte (heuristiques, pas d'analyse sémantique) :
  - TRACKERS   : traceurs chargés sans mécanisme de consentement visible
  - SECRETS    : clés d'API, mots de passe, clés privées en dur dans le code
  - CRYPTO     : hachage faible des mots de passe (MD5, SHA1, SHA256 sans sel…)
  - LOGS       : données personnelles écrites dans les logs
  - COOKIES    : cookies sans attributs Secure / HttpOnly / SameSite
  - TRANSPORT  : formulaires ou appels d'API en http:// (non chiffré)
  - FORMS      : cases de consentement pré-cochées
  - PROJET     : pages obligatoires absentes (mentions légales, confidentialité)

Usage :
  python scan_rgpd.py [CHEMIN] [--format md|json] [--output FICHIER]
                      [--fail-on critique|eleve|moyen|faible] [--exclude DOSSIER ...]

Exemples :
  python scan_rgpd.py .
  python scan_rgpd.py src --format json --output rapport.json
  python scan_rgpd.py . --fail-on eleve        # code retour 1 en CI si ≥ élevé

Limites : c'est un outil d'aide. Il produit des faux positifs et ne remplace
ni une revue humaine, ni l'avis d'un DPO ou d'un juriste.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from dataclasses import dataclass, asdict, field
from pathlib import Path

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

SEVERITES = ["critique", "eleve", "moyen", "faible"]
SEVERITE_RANG = {s: i for i, s in enumerate(SEVERITES)}
SEVERITE_LABEL = {
    "critique": "🔴 Critique",
    "eleve": "🟠 Élevé",
    "moyen": "🟡 Moyen",
    "faible": "🔵 Faible",
}

EXTENSIONS_SCANNEES = {
    ".py", ".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs", ".vue", ".svelte",
    ".php", ".rb", ".go", ".java", ".kt", ".cs", ".rs",
    ".html", ".htm", ".twig", ".erb", ".ejs", ".hbs", ".jinja", ".j2",
    ".env", ".yml", ".yaml", ".json", ".toml", ".ini", ".cfg", ".conf",
}
FICHIERS_SANS_EXTENSION = {".env", ".env.local", ".env.production", "Dockerfile"}

DOSSIERS_EXCLUS = {
    ".git", "node_modules", "vendor", "dist", "build", ".next", ".nuxt",
    "__pycache__", ".venv", "venv", "env", ".tox", "coverage", ".cache",
    "target", ".idea", ".vscode",
}

TAILLE_MAX_FICHIER = 1_000_000  # 1 Mo : on ignore les bundles minifiés énormes

# Marqueurs indiquant qu'un mécanisme de consentement existe dans le fichier
MARQUEURS_CONSENTEMENT = re.compile(
    r"consent|tarteaucitron|axeptio|didomi|cookiebot|onetrust|klaro|"
    r"orejime|cookieconsent|gtag\(\s*['\"]consent|hasConsent|cmp",
    re.IGNORECASE,
)

# ---------------------------------------------------------------------------
# Modèle
# ---------------------------------------------------------------------------


@dataclass
class Regle:
    id: str
    categorie: str
    severite: str
    titre: str
    pattern: re.Pattern
    conseil: str
    reference: str = ""
    extensions: set[str] | None = None        # None = toutes
    ignorer_si_consentement: bool = False      # ignore si le fichier gère le consentement


@dataclass
class Constat:
    regle: str
    categorie: str
    severite: str
    titre: str
    fichier: str
    ligne: int
    extrait: str
    conseil: str
    reference: str = ""


@dataclass
class Rapport:
    racine: str
    fichiers_scannes: int = 0
    constats: list[Constat] = field(default_factory=list)


# ---------------------------------------------------------------------------
# Règles
# ---------------------------------------------------------------------------

def r(pattern: str, flags: int = re.IGNORECASE) -> re.Pattern:
    return re.compile(pattern, flags)


WEB = {".html", ".htm", ".js", ".jsx", ".ts", ".tsx", ".vue", ".svelte",
       ".php", ".twig", ".erb", ".ejs", ".hbs", ".jinja", ".j2", ".mjs"}

REGLES: list[Regle] = [
    # --- TRACKERS ---------------------------------------------------------
    Regle(
        "TRK-001", "TRACKERS", "eleve",
        "Google Analytics / Tag Manager chargé sans consentement détecté",
        r(r"googletagmanager\.com/(gtag|gtm)|google-analytics\.com/analytics\.js|gtag\(\s*['\"]config"),
        "Ne charger le script qu'après consentement (CMP : tarteaucitron, Axeptio, Didomi…) "
        "ou utiliser Consent Mode v2 avec 'denied' par défaut.",
        "Art. 82 loi Informatique et Libertés ; lignes directrices CNIL cookies 2020",
        WEB, ignorer_si_consentement=True,
    ),
    Regle(
        "TRK-002", "TRACKERS", "eleve",
        "Pixel publicitaire / réseau social chargé sans consentement détecté",
        r(r"connect\.facebook\.net|fbq\(\s*['\"]init|snap\.licdn\.com|analytics\.tiktok\.com|"
          r"static\.ads-twitter\.com|bat\.bing\.com|googleadservices\.com"),
        "Les pixels publicitaires exigent un consentement préalable. Les bloquer jusqu'au choix de l'utilisateur.",
        "Art. 82 loi Informatique et Libertés",
        WEB, ignorer_si_consentement=True,
    ),
    Regle(
        "TRK-003", "TRACKERS", "moyen",
        "Outil d'analyse comportementale (session replay / heatmap)",
        r(r"static\.hotjar\.com|hotjar\.com/c/hotjar|clarity\.ms/tag|fullstory\.com|"
          r"cdn\.mxpnl\.com|cdn\.segment\.com|smartlook"),
        "Soumettre au consentement et masquer les champs de saisie (formulaires, données de paiement).",
        "Lignes directrices CNIL cookies ; art. 5.1.c RGPD (minimisation)",
        WEB, ignorer_si_consentement=True,
    ),
    Regle(
        "TRK-004", "TRACKERS", "faible",
        "Ressource tierce (Google Fonts, YouTube, Maps) transférant l'IP de l'utilisateur",
        r(r"fonts\.googleapis\.com|youtube\.com/embed|maps\.googleapis\.com|maps\.google\.com/maps"),
        "Auto-héberger les polices ; utiliser youtube-nocookie.com ou une vignette cliquable "
        "(chargement après action de l'utilisateur).",
        "Art. 44 s. RGPD (transferts hors UE)",
        WEB,
    ),

    # --- SECRETS ------------------------------------------------------------
    Regle(
        "SEC-001", "SECRETS", "critique",
        "Clé privée en dur dans le code",
        r(r"-----BEGIN (RSA |EC |DSA |OPENSSH |PGP )?PRIVATE KEY-----", 0),
        "Retirer la clé, la révoquer, et la stocker dans un gestionnaire de secrets.",
        "Art. 32 RGPD (sécurité du traitement)",
    ),
    Regle(
        "SEC-002", "SECRETS", "critique",
        "Clé d'accès AWS",
        r(r"\b(AKIA|ASIA)[0-9A-Z]{16}\b", 0),
        "Révoquer la clé dans IAM et utiliser des variables d'environnement / rôles IAM.",
        "Art. 32 RGPD",
    ),
    Regle(
        "SEC-003", "SECRETS", "critique",
        "Jeton de service connu (Stripe, GitHub, Slack, OpenAI, Google…)",
        r(r"\b(sk_live_[0-9a-zA-Z]{20,}|rk_live_[0-9a-zA-Z]{20,}|gh[pousr]_[A-Za-z0-9]{36,}|"
          r"xox[baprs]-[A-Za-z0-9-]{10,}|sk-[A-Za-z0-9_-]{32,}|AIza[0-9A-Za-z_-]{35})\b", 0),
        "Révoquer immédiatement le jeton et le déplacer dans un coffre de secrets.",
        "Art. 32 RGPD",
    ),
    Regle(
        "SEC-004", "SECRETS", "eleve",
        "Mot de passe ou secret affecté en dur",
        r(r"""(password|passwd|pwd|mot_de_passe|secret|api_?key|token|auth_?key)\s*[:=]\s*['"][^'"\s$%{}<>]{6,}['"]"""),
        "Utiliser une variable d'environnement ou un gestionnaire de secrets (Vault, Doppler, SOPS…).",
        "Art. 32 RGPD",
    ),
    Regle(
        "SEC-005", "SECRETS", "eleve",
        "Chaîne de connexion avec identifiants en clair",
        r(r"\b(postgres(ql)?|mysql|mongodb(\+srv)?|redis|amqp)://[^:\s/]+:[^@\s/]{3,}@"),
        "Externaliser la chaîne de connexion dans l'environnement.",
        "Art. 32 RGPD",
    ),

    # --- CRYPTO -------------------------------------------------------------
    Regle(
        "CRY-001", "CRYPTO", "critique",
        "Mot de passe haché avec un algorithme faible (MD5 / SHA1)",
        r(r"(md5|sha1)\s*\(.{0,40}(password|passwd|pwd|mdp|mot_de_passe)|"
          r"(password|passwd|pwd|mdp).{0,40}(md5|sha1)\s*\(|"
          r"hashlib\.(md5|sha1)\(.{0,40}(password|pwd|mdp)|createHash\(\s*['\"](md5|sha1)['\"]\)"),
        "Utiliser Argon2id, bcrypt ou scrypt (fonctions lentes et salées).",
        "Recommandation CNIL mots de passe (2022) ; art. 32 RGPD",
    ),
    Regle(
        "CRY-002", "CRYPTO", "eleve",
        "Mot de passe haché avec SHA-256/512 simple (rapide, potentiellement sans sel)",
        r(r"(sha256|sha512|sha-256|sha-512).{0,40}(password|passwd|pwd|mdp)|"
          r"(password|passwd|pwd|mdp).{0,40}(sha256|sha512)"),
        "Les hash rapides ne conviennent pas aux mots de passe : préférer Argon2id / bcrypt.",
        "Recommandation CNIL mots de passe (2022)",
    ),
    Regle(
        "CRY-003", "CRYPTO", "eleve",
        "Mot de passe « chiffré » en base64 (ce n'est pas du chiffrement)",
        r(r"(b64encode|btoa|base64_encode|Base64\.encode).{0,40}(password|pwd|mdp)"),
        "Le base64 est un simple encodage réversible. Hacher le mot de passe avec Argon2id / bcrypt.",
        "Art. 32 RGPD",
    ),
    Regle(
        "CRY-004", "CRYPTO", "moyen",
        "Vérification TLS désactivée",
        r(r"verify\s*=\s*False|rejectUnauthorized\s*:\s*false|NODE_TLS_REJECT_UNAUTHORIZED\s*=\s*['\"]?0|"
          r"InsecureSkipVerify\s*:\s*true|CURLOPT_SSL_VERIFYPEER\s*,\s*(false|0)"),
        "Ne jamais désactiver la vérification des certificats, même en dev (risque de fuite en prod).",
        "Art. 32 RGPD",
    ),

    # --- LOGS ---------------------------------------------------------------
    Regle(
        "LOG-001", "LOGS", "eleve",
        "Mot de passe ou secret écrit dans les logs",
        r(r"(console\.(log|info|debug|warn|error)|logger?\.(debug|info|warn|warning|error)|"
          r"logging\.(debug|info|warning|error)|print|error_log|Log\.[diwe])\s*\(.{0,80}"
          r"(password|passwd|pwd|mdp|token|secret|api_?key)"),
        "Ne jamais journaliser de secrets. Filtrer/masquer ces champs dans le logger.",
        "Art. 32 RGPD ; recommandation CNIL journalisation (2021)",
    ),
    Regle(
        "LOG-002", "LOGS", "moyen",
        "Donnée personnelle potentiellement écrite dans les logs",
        r(r"(console\.(log|info|debug)|logger?\.(debug|info)|logging\.(debug|info)|print)\s*\(.{0,80}"
          r"(email|e_mail|phone|telephone|tel\b|iban|nir|secu|ssn|birth|naissance|address|adresse|"
          r"req\.body|request\.body|request\.POST|\$_POST|user\b|utilisateur)"),
        "Minimiser : journaliser un identifiant technique (user_id) plutôt que l'e-mail ou l'objet complet.",
        "Art. 5.1.c RGPD (minimisation)",
    ),
    Regle(
        "LOG-003", "LOGS", "moyen",
        "Données de santé / sensibles manipulées : vérifier base légale et hébergement HDS",
        r(r"\b(diagnostic|pathologie|maladie|traitement_medical|ordonnance|medical_record|"
          r"health_data|religion|orientation_sexuelle|sexual_orientation|opinion_politique|syndical)\b"),
        "Données sensibles (art. 9 RGPD) : base légale spécifique, AIPD probable, "
        "hébergeur certifié HDS pour les données de santé.",
        "Art. 9 et 35 RGPD ; art. L1111-8 Code de la santé publique",
    ),

    # --- COOKIES ------------------------------------------------------------
    Regle(
        "CKE-001", "COOKIES", "moyen",
        "Cookie défini sans attribut Secure / HttpOnly / SameSite visible",
        r(r"(set_cookie|setcookie|res\.cookie|cookies\.set|response\.cookies\[|document\.cookie\s*=)"),
        "Définir Secure, HttpOnly (cookies de session) et SameSite=Lax/Strict. "
        "Vérifier aussi la durée : 13 mois max pour les traceurs.",
        "Lignes directrices CNIL cookies ; art. 32 RGPD",
    ),
    Regle(
        "CKE-002", "COOKIES", "faible",
        "Durée de cookie très longue (> 13 mois ?)",
        r(r"(max_?age|maxAge|expires)\s*[:=]\s*(3153600\d|[4-9]\d{7,}|\d{9,})"),
        "La CNIL recommande une durée de vie de 13 mois maximum pour les traceurs "
        "et une conservation du choix de 6 mois.",
        "Lignes directrices CNIL cookies 2020",
    ),

    # --- TRANSPORT ----------------------------------------------------------
    Regle(
        "TRS-001", "TRANSPORT", "eleve",
        "Formulaire ou appel d'API en HTTP non chiffré",
        r(r"""(action\s*=\s*['"]http://|fetch\(\s*['"]http://|axios\.(get|post|put)\(\s*['"]http://|"""
          r"""requests\.(get|post|put)\(\s*['"]http://)(?!localhost|127\.0\.0\.1|0\.0\.0\.0)"""),
        "Utiliser HTTPS pour toute transmission de données personnelles.",
        "Art. 32 RGPD",
    ),

    # --- FORMULAIRES --------------------------------------------------------
    Regle(
        "FRM-001", "FORMS", "eleve",
        "Case de consentement / newsletter pré-cochée",
        r(r"""<input[^>]*type\s*=\s*['"]checkbox['"][^>]*(newsletter|consent|optin|opt-in|marketing|partenaires)[^>]*\bchecked\b|"""
          r"""<input[^>]*\bchecked\b[^>]*(newsletter|consent|optin|opt-in|marketing|partenaires)"""),
        "Le consentement doit être un acte positif : la case ne doit jamais être cochée par défaut.",
        "Art. 4.11 et 7 RGPD ; CJUE Planet49 (2019) ; art. L34-5 CPCE (prospection)",
        WEB,
    ),
    Regle(
        "FRM-002", "FORMS", "faible",
        "Collecte du numéro de sécurité sociale (NIR)",
        r(r"""name\s*=\s*['"](nir|num_secu|numero_secu|securite_sociale|social_security)['"]"""),
        "Le NIR ne peut être traité que dans les cas prévus par décret (décret-cadre NIR). "
        "Vérifier la légitimité de la collecte.",
        "Art. 30 loi Informatique et Libertés ; décret n° 2019-341",
        WEB,
    ),
]

# Pages obligatoires (vérification au niveau du projet)
PAGES_OBLIGATOIRES = {
    "mentions légales": re.compile(r"mentions[-_ ]?legales|legal[-_ ]?notice|imprint", re.I),
    "politique de confidentialité": re.compile(
        r"confidentialite|privacy|donnees[-_ ]?personnelles|vie[-_ ]?privee", re.I),
    "gestion des cookies": re.compile(r"cookies?|tarteaucitron|axeptio|didomi|consent", re.I),
}

# ---------------------------------------------------------------------------
# Scan
# ---------------------------------------------------------------------------


def doit_scanner(chemin: Path) -> bool:
    if chemin.name in FICHIERS_SANS_EXTENSION or chemin.name.startswith(".env"):
        return True
    if chemin.suffix.lower() not in EXTENSIONS_SCANNEES:
        return False
    if chemin.name.endswith((".min.js", ".min.css", ".map", "package-lock.json", "yarn.lock")):
        return False
    try:
        return chemin.stat().st_size <= TAILLE_MAX_FICHIER
    except OSError:
        return False


def lister_fichiers(racine: Path, exclus: set[str]):
    if racine.is_file():
        yield racine
        return
    for dossier, sous_dossiers, fichiers in os.walk(racine):
        sous_dossiers[:] = [d for d in sous_dossiers if d not in exclus]
        for nom in fichiers:
            chemin = Path(dossier) / nom
            if doit_scanner(chemin):
                yield chemin


def ligne_ignoree(ligne: str) -> bool:
    """Permet d'ignorer une ligne avec un commentaire `rgpd-ignore`."""
    return "rgpd-ignore" in ligne


def cookie_bien_configure(lignes: list[str], index: int) -> bool:
    """Regarde la ligne et les 3 suivantes pour secure + httponly + samesite."""
    bloc = " ".join(lignes[index:index + 4]).lower()
    return all(attr in bloc for attr in ("secure", "httponly", "samesite"))


def tronquer(texte: str, n: int = 140) -> str:
    texte = texte.strip()
    return texte if len(texte) <= n else texte[: n - 1] + "…"


def masquer_secret(texte: str) -> str:
    """Évite de recopier un secret en clair dans le rapport."""
    return re.sub(r"(['\"=:]\s*['\"]?)([A-Za-z0-9_\-+/]{4})[A-Za-z0-9_\-+/.]{6,}",
                  r"\1\2********", texte)


def scanner_fichier(chemin: Path, racine: Path, rapport: Rapport, indices_projet: dict) -> None:
    try:
        contenu = chemin.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return

    rapport.fichiers_scannes += 1
    relatif = str(chemin.relative_to(racine)) if racine.is_dir() else chemin.name

    # Indices pour la vérification des pages obligatoires
    for nom, motif in PAGES_OBLIGATOIRES.items():
        if motif.search(relatif) or motif.search(contenu[:20000]):
            indices_projet[nom] = True

    a_consentement = bool(MARQUEURS_CONSENTEMENT.search(contenu))
    lignes = contenu.splitlines()
    ext = chemin.suffix.lower()

    for regle in REGLES:
        if regle.extensions is not None and ext not in regle.extensions:
            continue
        if regle.ignorer_si_consentement and a_consentement:
            continue
        for i, ligne in enumerate(lignes):
            if len(ligne) > 2000 or ligne_ignoree(ligne):
                continue
            if not regle.pattern.search(ligne):
                continue
            if regle.id == "CKE-001" and cookie_bien_configure(lignes, i):
                continue
            extrait = tronquer(ligne)
            if regle.categorie == "SECRETS":
                extrait = masquer_secret(extrait)
            rapport.constats.append(Constat(
                regle=regle.id, categorie=regle.categorie, severite=regle.severite,
                titre=regle.titre, fichier=relatif, ligne=i + 1, extrait=extrait,
                conseil=regle.conseil, reference=regle.reference,
            ))


def verifier_projet(rapport: Rapport, indices_projet: dict) -> None:
    for nom in PAGES_OBLIGATOIRES:
        if not indices_projet.get(nom):
            rapport.constats.append(Constat(
                regle="PRJ-001", categorie="PROJET", severite="moyen",
                titre=f"Aucune trace de page « {nom} » dans le projet",
                fichier="(projet)", ligne=0, extrait="",
                conseil="Vérifier que la page existe et qu'elle est accessible depuis toutes les pages du site.",
                reference="Art. 6 III LCEN (mentions légales) ; art. 13 RGPD (information) ; "
                          "art. 82 loi Informatique et Libertés (cookies)",
            ))


def scanner(racine: Path, exclus: set[str]) -> Rapport:
    rapport = Rapport(racine=str(racine.resolve()))
    indices_projet: dict = {}
    for fichier in lister_fichiers(racine, exclus):
        scanner_fichier(fichier, racine, rapport, indices_projet)
    if racine.is_dir():
        verifier_projet(rapport, indices_projet)
    rapport.constats.sort(key=lambda c: (SEVERITE_RANG[c.severite], c.fichier, c.ligne))
    return rapport


# ---------------------------------------------------------------------------
# Sorties
# ---------------------------------------------------------------------------


def compter(rapport: Rapport) -> dict[str, int]:
    comptes = {s: 0 for s in SEVERITES}
    for c in rapport.constats:
        comptes[c.severite] += 1
    return comptes


def rendu_markdown(rapport: Rapport) -> str:
    comptes = compter(rapport)
    out = [
        "# Rapport de conformité RGPD (scan statique)",
        "",
        f"- **Racine** : `{rapport.racine}`",
        f"- **Fichiers analysés** : {rapport.fichiers_scannes}",
        f"- **Constats** : {len(rapport.constats)}",
        "",
        "| Sévérité | Nombre |",
        "|---|---|",
    ]
    out += [f"| {SEVERITE_LABEL[s]} | {comptes[s]} |" for s in SEVERITES]
    out.append("")

    if not rapport.constats:
        out.append("✅ Aucun problème détecté par les heuristiques. "
                   "Une revue manuelle reste nécessaire.")
        return "\n".join(out)

    for sev in SEVERITES:
        constats = [c for c in rapport.constats if c.severite == sev]
        if not constats:
            continue
        out += [f"## {SEVERITE_LABEL[sev]}", ""]
        for c in constats:
            lieu = c.fichier if c.ligne == 0 else f"{c.fichier}:{c.ligne}"
            out.append(f"### [{c.regle}] {c.titre}")
            out.append(f"- **Emplacement** : `{lieu}`")
            if c.extrait:
                out.append(f"- **Extrait** : `{c.extrait.replace('`', 'ʼ')}`")
            out.append(f"- **Correction** : {c.conseil}")
            if c.reference:
                out.append(f"- **Référence** : {c.reference}")
            out.append("")

    out += [
        "---",
        "_Scan heuristique : des faux positifs sont possibles. Pour ignorer une ligne "
        "volontairement, ajoutez le commentaire `rgpd-ignore`. Ce rapport ne remplace "
        "pas l'avis d'un DPO ou d'un juriste._",
    ]
    return "\n".join(out)


def rendu_json(rapport: Rapport) -> str:
    data = {
        "racine": rapport.racine,
        "fichiers_scannes": rapport.fichiers_scannes,
        "resume": compter(rapport),
        "constats": [asdict(c) for c in rapport.constats],
    }
    return json.dumps(data, ensure_ascii=False, indent=2)


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Scanner statique de conformité RGPD / lois françaises.")
    parser.add_argument("chemin", nargs="?", default=".", help="Dossier ou fichier à analyser")
    parser.add_argument("--format", choices=["md", "json"], default="md")
    parser.add_argument("--output", "-o", help="Écrire le rapport dans un fichier")
    parser.add_argument("--fail-on", choices=SEVERITES,
                        help="Code retour 1 si un constat de cette sévérité (ou plus grave) existe")
    parser.add_argument("--exclude", nargs="*", default=[],
                        help="Dossiers supplémentaires à exclure")
    args = parser.parse_args(argv)

    racine = Path(args.chemin)
    if not racine.exists():
        print(f"Erreur : chemin introuvable : {racine}", file=sys.stderr)
        return 2

    rapport = scanner(racine, DOSSIERS_EXCLUS | set(args.exclude))
    sortie = rendu_json(rapport) if args.format == "json" else rendu_markdown(rapport)

    if args.output:
        Path(args.output).write_text(sortie, encoding="utf-8")
        print(f"Rapport écrit dans {args.output} ({len(rapport.constats)} constats).")
    else:
        print(sortie)

    if args.fail_on:
        seuil = SEVERITE_RANG[args.fail_on]
        if any(SEVERITE_RANG[c.severite] <= seuil for c in rapport.constats):
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())