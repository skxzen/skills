---
name: conformite-rgpd-france
description: >
  Audite et corrige du code (web, mobile, backend) pour la conformité au RGPD,
  à la loi Informatique et Libertés, aux recommandations de la CNIL (cookies,
  mots de passe, journalisation), à la LCEN (mentions légales), au Code de la
  consommation (e-commerce) et au RGAA (accessibilité). À utiliser quand
  l'utilisateur demande une revue RGPD, un audit cookies, une analyse de données
  personnelles dans le code, la création d'une bannière de consentement, d'une
  politique de confidentialité, de mentions légales, ou d'une fonctionnalité de
  suppression/export de compte.
---

# Conformité RGPD & droit français du numérique

## ⚠️ Avertissement (à rappeler dans chaque rapport)

Ce skill fournit une **aide technique à la conformité**, pas un avis juridique.
Les cas sensibles (données de santé, mineurs, transferts hors UE, profilage,
vidéosurveillance, données biométriques) doivent être validés par un DPO ou un
juriste. Toujours signaler quand une conclusion dépend du contexte métier.

---

## 1. Quand utiliser ce skill

Déclencheurs typiques :
- « Mon site est-il conforme RGPD ? », « audit cookies », « revue CNIL »
- Ajout d'analytics, de pixels publicitaires, de chat tiers, d'embeds (YouTube, Maps…)
- Création de formulaires (inscription, contact, newsletter, paiement)
- Mise en place de logs, de monitoring, d'un outil de support
- Fonctionnalités « supprimer mon compte », « exporter mes données »
- Rédaction de mentions légales, politique de confidentialité, CGV

---

## 2. Workflow

1. **Cartographier** le projet
   - Stack (framework front, backend, BDD, hébergeur, services tiers).
   - Lancer le scanner : `python scripts/scan_rgpd.py <chemin_du_projet> --format md`
   - Lire `package.json`, `requirements.txt`, `composer.json`, `Gemfile`,
     `.env.example`, fichiers de config d'infra pour lister les **sous-traitants**.
2. **Inventorier les données personnelles**
   - Repérer les modèles/schémas : email, nom, téléphone, adresse, IP, géoloc,
     date de naissance, NIR, IBAN, données de santé, identifiants d'appareil.
   - Pour chaque donnée : finalité, base légale, durée de conservation, destinataires.
3. **Auditer** selon la checklist (section 3), par ordre de sévérité.
4. **Corriger** : proposer des patchs concrets (diff), jamais seulement des conseils vagues.
5. **Rendre un rapport** au format de la section 5.
6. **Documenter** : proposer le squelette du registre des traitements (art. 30)
   et des textes (politique de confidentialité, mentions légales) si absents.

Ne jamais : inventer une base légale, affirmer qu'un projet est « 100 % conforme »,
ou supprimer des données de production sans confirmation explicite.

---

## 3. Checklist d'audit

Niveaux de sévérité :
- 🔴 **CRITIQUE** : risque de sanction ou de fuite de données immédiat
- 🟠 **IMPORTANT** : non-conformité claire, à corriger rapidement
- 🟡 **À VÉRIFIER** : dépend du contexte, nécessite une décision humaine
- 🟢 **BONNE PRATIQUE** : recommandé, pas strictement obligatoire

### 3.1 Cookies & traceurs (art. 82 loi I&L, lignes directrices CNIL 2020)

| Règle | Sévérité si absent |
|---|---|
| Aucun traceur non essentiel déposé **avant** consentement | 🔴 |
| Bouton « Tout refuser » aussi visible et accessible que « Tout accepter » (même niveau) | 🔴 |
| Pas de consentement par simple poursuite de la navigation ou par scroll | 🔴 |
| Consentement granulaire par finalité (mesure d'audience, pub, réseaux sociaux…) | 🟠 |
| Retrait du consentement aussi simple que son recueil (lien permanent « Gérer les cookies ») | 🟠 |
| Durée de vie des traceurs ≤ 13 mois ; choix conservé puis redemandé périodiquement (≈ 6 mois recommandé par la CNIL) | 🟠 |
| Preuve du consentement conservée (horodatage, version de la bannière, choix) | 🟡 |
| Embeds tiers (YouTube, Maps, Twitter/X) chargés seulement après consentement ou en mode « click-to-load » | 🟠 |

Exemptés de consentement : cookies strictement nécessaires (session, panier,
sécurité/CSRF, mémorisation du choix de consentement, équilibrage de charge) et
certaines mesures d'audience **configurées selon les conditions CNIL**
(finalité limitée, données non recoupées, pas de transfert illégal).

**Anti-pattern à détecter :**
```html
<!-- 🔴 Chargé inconditionnellement dans le <head> -->
<script async src="https://www.googletagmanager.com/gtag/js?id=G-XXXX"></script>
```

**Correction type :**
```js
// Chargement conditionnel après consentement explicite
function onConsentChange(consent) {
  if (consent.analytics === true) {
    const s = document.createElement('script');
    s.src = 'https://www.googletagmanager.com/gtag/js?id=G-XXXX';
    s.async = true;
    document.head.appendChild(s);
  }
}
```

Signaler aussi : Google Analytics et outils US → 🟡 vérifier l'encadrement des
transferts (Data Privacy Framework, clauses contractuelles types) ; proposer des
alternatives exemptables (Matomo configuré selon la CNIL, Plausible auto-hébergé…).

### 3.2 Collecte & formulaires (art. 5, 6, 13 RGPD)

- 🟠 **Minimisation** : chaque champ doit être justifié par une finalité. Un
  formulaire de contact n'a pas besoin de la date de naissance ou du téléphone obligatoire.
- 🟠 **Information au point de collecte** : mention courte sous le formulaire
  (responsable, finalité, base légale, durée, droits, lien vers la politique).
- 🔴 **Cases pré-cochées** pour la newsletter ou la prospection : interdit.
- 🟠 **Prospection par email B2C** : consentement préalable (art. L.34-5 CPCE),
  sauf client existant pour produits analogues avec opposition simple possible.
- 🟠 **Lien de désinscription** fonctionnel dans chaque email marketing.
- 🟡 **Mineurs** : en France, consentement seul possible à partir de **15 ans**
  pour les services en ligne (art. 45 loi I&L) ; en dessous, consentement
  conjoint avec le titulaire de l'autorité parentale.

**Mention type au point de collecte :**
```text
Les informations recueillies sont traitées par [Responsable] pour [finalité],
sur la base de [base légale]. Elles sont conservées [durée]. Vous pouvez
exercer vos droits d'accès, de rectification, d'effacement, d'opposition et
de portabilité à [contact]. Plus d'infos : [lien politique de confidentialité].
Vous pouvez introduire une réclamation auprès de la CNIL.
```

### 3.3 Sécurité (art. 32 RGPD, recommandations CNIL)

- 🔴 Mots de passe stockés en clair, en MD5, SHA-1 ou SHA-256 sans sel → utiliser
  **Argon2id** (ou bcrypt/scrypt).
- 🔴 Secrets, clés d'API ou identifiants BDD committés dans le dépôt.
- 🔴 Données personnelles transmises en HTTP non chiffré.
- 🟠 Politique de mot de passe : viser l'équivalent de **80 bits d'entropie**
  selon la recommandation CNIL (ex. 12 caractères avec 4 types), ou une
  politique plus courte compensée par des mesures complémentaires (MFA,
  limitation des tentatives).
- 🟠 Limitation du nombre de tentatives de connexion (rate limiting, temporisation).
- 🟠 Pas de mot de passe envoyé en clair par email.
- 🟠 Données sensibles chiffrées au repos quand c'est pertinent (santé, NIR, IBAN).
- 🟢 En-têtes de sécurité : `Strict-Transport-Security`, `Content-Security-Policy`,
  `X-Content-Type-Options`, `Referrer-Policy`.
- 🟠 Contrôle d'accès : vérifier les IDOR (`/api/users/:id` accessible à n'importe qui).

**Anti-pattern :**
```python
# 🔴
hashed = hashlib.sha256(password.encode()).hexdigest()
```
**Correction :**
```python
from argon2 import PasswordHasher
ph = PasswordHasher()
hashed = ph.hash(password)
ph.verify(hashed, password_saisi)
```

### 3.4 Journalisation & logs

- 🔴 Mots de passe, tokens, numéros de carte, IBAN ou données de santé dans les logs.
- 🟠 Emails, téléphones, adresses IP complètes logués sans nécessité → masquer
  ou pseudonymiser (`j***@domaine.fr`, hash salé de l'IP).
- 🟠 Durée de conservation des logs définie : la CNIL recommande en général
  **6 mois à 1 an** pour les journaux de sécurité.
- 🟡 Outils tiers de monitoring (Sentry, Datadog, LogRocket, Hotjar…) :
  vérifier le masquage des champs, l'enregistrement de sessions (session replay
  = consentement souvent nécessaire) et la localisation des données.

**Anti-pattern :**
```js
logger.info(`Login attempt: ${JSON.stringify(req.body)}`); // 🔴 contient le mot de passe
```
**Correction :**
```js
logger.info('Login attempt', { user: maskEmail(req.body.email) });
```

### 3.5 Droits des personnes (art. 15 à 22 RGPD)

Vérifier qu'il existe un moyen (automatisé ou procédure documentée) de :
- 🟠 **Accès / portabilité** : export des données dans un format structuré (JSON, CSV).
- 🟠 **Effacement** : suppression réelle du compte **et** des données associées
  (tables liées, fichiers uploadés, outils tiers : CRM, emailing, analytics).
  Attention au « soft delete » éternel (`deleted_at` sans purge).
- 🟠 **Rectification** : modification du profil.
- 🟠 **Opposition** à la prospection.
- Délai légal de réponse : **1 mois** (prolongeable de 2 mois si complexe).

**Squelette de suppression à proposer :**
```python
def delete_user_account(user_id: str) -> None:
    with db.transaction():
        anonymize_orders(user_id)        # obligations comptables : conserver la facture, anonymiser le reste
        delete_user_files(user_id)       # stockage objet (S3…)
        delete_sessions(user_id)
        db.users.hard_delete(user_id)
    enqueue("purge_third_parties", user_id)  # CRM, emailing, support
    audit_log("account_deleted", subject=hash_id(user_id))
```

### 3.6 Durées de conservation

Chercher l'absence de purge automatique (cron, TTL, job planifié). Repères usuels :

| Donnée | Durée indicative |
|---|---|
| Compte inactif | Suppression ou anonymisation après une période définie (ex. 2–3 ans) avec relance préalable |
| Prospects (pas clients) | 3 ans à compter du dernier contact (référentiel CNIL) |
| Clients (relation commerciale) | Durée de la relation + 3 ans pour la prospection |
| Pièces comptables / factures | 10 ans (Code de commerce, art. L.123-22) |
| Données de trafic / connexion (hébergeurs) | 1 an (obligations LCEN / CPCE) |
| Cookies / traceurs | 13 mois max |
| CV de candidats non retenus | 2 ans max après le dernier contact, sauf opposition |

🟡 Toujours présenter ces durées comme des **repères** à valider selon le contexte.

### 3.7 Sous-traitants & transferts hors UE (art. 28, 44 et suivants)

- 🟡 Lister tous les services tiers recevant des données (hébergement, email
  transactionnel, paiement, analytics, IA/LLM, support).
- 🟠 Contrat de sous-traitance (DPA) signé avec chacun.
- 🟡 Transferts hors UE : vérifier la base (décision d'adéquation, Data Privacy
  Framework pour les entreprises US certifiées, clauses contractuelles types).
- 🔴 **Données envoyées à une API d'IA** (prompts contenant des données
  personnelles) sans information des utilisateurs ni vérification des
  conditions (réutilisation pour l'entraînement, localisation, durée de rétention).

### 3.8 Données sensibles & cas particuliers

- 🔴 **Données de santé** (art. 9 RGPD) : base légale spécifique, et
  hébergement chez un prestataire certifié **HDS** si hébergement pour compte de
  tiers (art. L.1111-8 Code de la santé publique).
- 🔴 **NIR** (numéro de sécurité sociale) : usage très encadré, ne pas le
  collecter « au cas où ».
- 🟠 Biométrie, géolocalisation continue, profilage, décisions automatisées
  (art. 22) → souvent **AIPD** obligatoire (art. 35).
- 🟠 Violation de données : procédure de notification à la CNIL sous **72 h**
  (art. 33) et information des personnes si risque élevé (art. 34).

### 3.9 Mentions légales (LCEN, art. 6 III)

🟠 Page accessible depuis toutes les pages, contenant au minimum :
- Éditeur : nom/raison sociale, adresse, téléphone, email ; pour une société :
  forme juridique, capital, RCS/SIREN, n° TVA intracommunautaire
- Directeur de la publication
- Hébergeur : nom, raison sociale, adresse, téléphone

### 3.10 E-commerce (Code de la consommation)

- 🟠 CGV accessibles avant la commande, acceptées explicitement.
- 🟠 Bouton de validation explicite : « Commande avec obligation de paiement » (ou équivalent non ambigu).
- 🟠 Information sur le **droit de rétractation de 14 jours** + formulaire type.
- 🟠 Prix TTC affichés, frais de livraison indiqués avant validation.
- 🟠 Lien vers la plateforme de médiation de la consommation (médiateur désigné).
- 🟢 Pour les abonnements : résiliation en ligne simple (« résiliation en 3 clics »,
  loi du 16 août 2022).

### 3.11 Accessibilité (RGAA)

- 🟠 Obligation pour les services publics, et depuis le **28 juin 2025** pour de
  nombreux services privés (e-commerce, banque, transport…) via la transposition
  de l'European Accessibility Act. Les micro-entreprises de services sont en
  général exemptées : 🟡 à vérifier.
- Points rapides à contrôler dans le code : `alt` sur les images, labels de
  formulaire associés, contrastes, navigation clavier, `lang` sur `<html>`,
  hiérarchie des titres, focus visible, bannière cookies elle-même accessible.
- 🟠 Déclaration d'accessibilité et mention « Accessibilité : non/partiellement/totalement conforme » en pied de page quand l'obligation s'applique.

---

## 4. Scripts et ressources

```
conformite-rgpd-france/
├── SKILL.md
├── scripts/
│   └── scan_rgpd.py          # scanner statique (traceurs, secrets, logs, hash faibles, PII)
└── templates/
    ├── politique-confidentialite.md
    ├── mentions-legales.md
    └── registre-traitements.csv
```

Utilisation du scanner :
```bash
python scripts/scan_rgpd.py ./mon-projet --format md > rapport_rgpd.md
python scripts/scan_rgpd.py ./mon-projet --format json --min-severity important
```

Le scanner produit des **pistes**, pas des verdicts : toujours relire chaque
résultat dans son contexte avant de le présenter comme une non-conformité
(faux positifs fréquents dans les tests, fixtures, docs).

---

## 5. Format du rapport

```markdown
# Rapport de conformité — [Nom du projet]
Date : [date] · Périmètre : [dépôt / URL / modules]

> Aide technique à la conformité — ne remplace pas un avis juridique.

## Synthèse
- 🔴 Critiques : X · 🟠 Importants : Y · 🟡 À vérifier : Z
- Top 3 des actions prioritaires : …

## Inventaire des données personnelles
| Donnée | Où (fichier/table) | Finalité | Base légale | Conservation | Destinataires |

## Sous-traitants détectés
| Service | Données transmises | Hors UE ? | Encadrement |

## Constats
### 🔴 [Titre court]
- **Où** : `chemin/fichier.ext:ligne`
- **Problème** : …
- **Référence** : RGPD art. X / CNIL / LCEN…
- **Correction** : (diff ou extrait de code)

## Documents manquants
- [ ] Politique de confidentialité
- [ ] Mentions légales
- [ ] Registre des traitements
- [ ] Procédure de violation de données
- [ ] AIPD (si applicable)
```

---

## 6. Règles de comportement

- Toujours citer **l'emplacement exact** (fichier, ligne) d'un problème.
- Toujours proposer un **correctif concret**, adapté à la stack détectée.
- Distinguer clairement **obligation légale**, **recommandation CNIL** et **bonne pratique**.
- Ne pas sur-alerter : un email dans une fixture de test n'est pas une fuite.
- Si une info manque (finalité, base légale, hébergeur), poser la question au
  lieu de supposer.
- Les textes et seuils évoluent : en cas de doute sur une durée ou une
  obligation récente, le signaler et renvoyer vers cnil.fr / legifrance.gouv.fr.