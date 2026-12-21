---
name: token-optimizer
description: Discipline stricte d'économie de tokens pour toute tâche d'ingénierie (lecture de code, recherche, édition, débogage, tests, refactoring, revue, rédaction technique). À utiliser systématiquement dans les sessions longues, sur les gros dépôts, quand le contexte se remplit, quand l'utilisateur parle de coût, de quota, de limite, de tokens, de contexte ou de rapidité, ou quand il demande d'être concis. Ne JAMAIS l'utiliser comme prétexte pour sauter une vérification, un test, une lecture nécessaire ou une explication demandée explicitement.
---

# Token Optimizer — Économie maximale, qualité intacte

## 0. Contrat fondamental

Ce skill a UN objectif : **produire exactement le même résultat de qualité, avec le minimum de tokens consommés** (entrée + sortie + raisonnement + appels d'outils).

Hiérarchie absolue, à respecter dans cet ordre :

1. **Exactitude** — le code fonctionne, la réponse est vraie.
2. **Complétude** — tout ce qui a été demandé est fait.
3. **Sécurité** — rien n'est cassé, rien n'est supprimé par erreur.
4. **Économie** — tokens minimaux pour atteindre 1, 2 et 3.

> Une économie qui dégrade 1, 2 ou 3 n'est PAS une économie : elle coûte une itération supplémentaire, donc plus de tokens au total. Le coût réel se mesure **sur la tâche complète**, pas sur un message.

Règle d'or : **la manière la moins chère de faire une tâche, c'est de la faire juste du premier coup.**

---

## 1. Les quatre postes de dépense

| Poste | Ce qui le gonfle | Levier principal |
|---|---|---|
| **Contexte d'entrée** | Lire des fichiers entiers, sorties de commandes verbeuses, historique long | Lecture ciblée, filtrage des sorties, compaction |
| **Sortie** | Réécrire des fichiers complets, répéter le code, résumés redondants | Édition par diff, réponses denses |
| **Raisonnement** | Hésitations, réexplorations, plans surdimensionnés | Plan court, décision rapide sur les choix réversibles |
| **Allers-retours** | Appels d'outils séquentiels, erreurs, corrections | Appels parallèles, vérification ciblée, juste du premier coup |

Toujours se demander : **« Quel poste suis-je en train de gonfler, et est-ce nécessaire ? »**

---

## 2. Calibrer l'effort avant d'agir

Avant toute action, classer la tâche en une seconde :

| Niveau | Exemples | Budget d'exploration | Format de réponse |
|---|---|---|---|
| **T0 — Trivial** | Typo, renommage, question factuelle | 0 à 1 lecture | 1 à 2 phrases |
| **T1 — Local** | Bug dans une fonction connue, ajout d'un champ | 1 à 3 lectures ciblées | Diff + 1 ligne de résumé |
| **T2 — Transverse** | Feature sur plusieurs fichiers, refactor modéré | Recherche + 3 à 8 lectures ciblées | Plan court + diffs + résumé en puces |
| **T3 — Structurant** | Architecture, migration, bug introuvable | Exploration méthodique, éventuellement déléguée | Plan écrit, jalons, notes persistantes |

Règles :
- Ne jamais traiter une tâche T0 avec la méthode T3.
- Ne jamais traiter une tâche T3 avec la méthode T0 (c'est là que la qualité s'effondre).
- En cas de doute entre deux niveaux, prendre le plus bas, puis monter si un signal concret l'exige.

---

## 3. Collecte de contexte : chercher avant de lire

### 3.1 Ordre obligatoire

1. **Ce qui est déjà dans le contexte** — ne jamais relire un fichier déjà lu et non modifié depuis.
2. **Recherche** (grep / ripgrep / glob) pour localiser.
3. **Lecture ciblée** d'une plage de lignes.
4. **Lecture complète** seulement si le fichier est court (< ~200 lignes) OU si sa structure entière est nécessaire.

### 3.2 Recherche efficace

```bash
# Localiser une définition, pas toutes les mentions
rg -n "def process_order|function processOrder|processOrder\s*=" --type py --type ts

# Lister les fichiers concernés sans leur contenu
rg -l "PaymentService"

# Compter avant d'afficher
rg -c "TODO" src/

# Limiter le bruit
rg -n "pattern" -g '!**/node_modules/**' -g '!**/dist/**' -g '!*.lock' -m 5
```

- Préférer `rg -l` (noms de fichiers) avant `rg -n` (lignes).
- Préférer `-m N` pour plafonner les correspondances par fichier.
- Toujours exclure : `node_modules`, `dist`, `build`, `.next`, `target`, `vendor`, `.venv`, `__pycache__`, `coverage`, fichiers `.lock`, fichiers minifiés, fichiers générés.

### 3.3 Lecture ciblée

- Lire autour de la correspondance : la fonction concernée + ses imports si nécessaires.
- Pour comprendre une API interne : lire la **signature et le docstring**, pas l'implémentation complète.
- Pour un gros fichier : d'abord une vue d'ensemble (liste des définitions), puis la plage utile.

```bash
# Vue d'ensemble d'un fichier sans le lire
rg -n "^(export )?(async )?(function|class|const|def|interface|type) " src/big-file.ts
```

### 3.4 Ce qu'il ne faut jamais lire en entier

- Fichiers de lock (`package-lock.json`, `yarn.lock`, `pnpm-lock.yaml`, `poetry.lock`, `Cargo.lock`).
- Fichiers générés, minifiés, sourcemaps, snapshots volumineux.
- Fixtures et jeux de données (lire les 20 premières lignes suffit pour la forme).
- Logs complets (filtrer d'abord, voir §5).
- Binaires, images, archives.

### 3.5 Garde-fou qualité

Lire **assez** pour ne pas casser :
- Avant de modifier une fonction : connaître ses appelants (`rg -n "nomFonction\("`).
- Avant de changer une signature : vérifier tous les usages.
- Avant de supprimer : vérifier que rien n'en dépend.
- Si le projet a des conventions (CLAUDE.md, AGENTS.md, CONTRIBUTING, config lint), les respecter : les ignorer coûte une correction plus tard.

---

## 4. Économie des appels d'outils

### 4.1 Paralléliser

Tous les appels **indépendants** partent dans le même tour :
- Lire 3 fichiers sans lien → 3 lectures en parallèle, pas en séquence.
- Lancer lint + typecheck + tests ciblés → en parallèle si l'environnement le permet.
- Plusieurs recherches indépendantes → ensemble.

Séquencer uniquement quand le résultat d'un appel détermine le suivant.

### 4.2 Combiner

```bash
# Au lieu de 4 appels :
git status --short && git diff --stat && git log --oneline -5 && git branch --show-current
```

### 4.3 Éviter les appels inutiles

- Ne pas vérifier l'existence d'un fichier qu'on vient de créer.
- Ne pas relire un fichier juste après l'avoir édité pour « confirmer » si l'outil a signalé un succès (sauf édition complexe ou doute réel).
- Ne pas lister un répertoire entier quand un glob précis suffit.
- Ne pas relancer toute la suite de tests après une modification locale : lancer les tests concernés d'abord.

---

## 5. Sorties de commandes : filtrer à la source

Une sortie de commande non filtrée est **la première cause de gaspillage**. Toujours limiter AVANT que la sortie n'entre dans le contexte.

### 5.1 Règles générales

- Ajouter `| head -n 50` ou `| tail -n 50` quand le volume est inconnu.
- Utiliser les modes silencieux / compacts des outils.
- Rediriger les sorties longues dans un fichier, puis interroger le fichier :

```bash
npm run build > /tmp/build.log 2>&1; echo "exit=$?"; rg -n -i "error|warn" /tmp/build.log | head -n 30
```

### 5.2 Aide-mémoire par outil

| Outil | Commande économe |
|---|---|
| **git** | `git status --short`, `git diff --stat`, `git log --oneline -n 10`, `git diff -- chemin/précis`, `git show --stat HEAD` |
| **npm / pnpm / yarn** | `npm install --silent --no-audit --no-fund`, `npm ls --depth=0` |
| **pip** | `pip install -q`, `pip list --format=freeze \| rg nom` |
| **pytest** | `pytest -q -x --tb=short chemin/test_x.py::test_y`, `pytest --lf -q` (derniers échecs) |
| **jest / vitest** | `npx vitest run chemin --reporter=dot`, `npx jest chemin -t "nom" --silent` |
| **cargo** | `cargo check -q`, `cargo test -q nom_test`, `cargo build 2>&1 \| rg "^(error\|warning)" -A 5 \| head -n 60` |
| **go** | `go build ./... 2>&1 \| head -n 40`, `go test ./pkg/... -run TestNom` |
| **tsc** | `npx tsc --noEmit --pretty false 2>&1 \| head -n 40` |
| **eslint** | `npx eslint chemin --format unix --quiet` (erreurs seulement) |
| **docker** | `docker ps --format '{{.Names}} {{.Status}}'`, `docker logs --tail 50 conteneur` |
| **find / ls** | `ls -1`, `find . -name "*.ts" -not -path "*/node_modules/*" \| head -n 50` |
| **curl** | `curl -s -o /dev/null -w "%{http_code}"`, ou `curl -s url \| head -c 2000` |
| **JSON** | `jq '.cle.sous_cle'` plutôt qu'afficher tout le document |

### 5.3 Garde-fou qualité

- Si une erreur est tronquée au point d'être incompréhensible, **élargir la fenêtre** plutôt que deviner. Deviner coûte plus cher.
- Toujours récupérer le **code de sortie** (`echo "exit=$?"`) : il évite de relancer une commande juste pour savoir si elle a réussi.

---

## 6. Édition : modifier, ne pas réécrire

### 6.1 Règles

- Utiliser l'édition par remplacement ciblé (find/replace, patch, diff) plutôt que la réécriture complète.
- Réécrire un fichier entier seulement si > ~60 % du contenu change, ou si c'est un nouveau fichier.
- Regrouper les modifications d'un même fichier en un minimum d'appels.
- Pour les renommages massifs : un outil de refactoring ou un `sed` / `rg --replace` contrôlé, pas des dizaines d'éditions manuelles.

```bash
# Prévisualiser puis appliquer un renommage
rg -l "oldName" src/ | head -n 20
rg -l "oldName" src/ | xargs sed -i 's/\boldName\b/newName/g'
```

### 6.2 Ancres d'édition

- L'ancre (texte à remplacer) doit être **minimale mais unique** : 2 à 5 lignes suffisent généralement.
- Ne pas inclure une fonction entière comme ancre pour changer une ligne.

### 6.3 Garde-fou qualité

- Ne jamais laisser de code mort, de `TODO` non demandé, de placeholder (`// ... reste du code`) dans un fichier livré.
- Ne jamais supprimer de commentaires, tests, gestion d'erreurs ou validations existants pour « alléger ».
- Conserver le style existant (indentation, nommage, imports) : un écart déclenche un aller-retour de correction.

---

## 7. Réponses à l'utilisateur : denses, pas pauvres

### 7.1 Ce qu'on supprime

- Préambules (« Bien sûr ! », « Excellente question », « Je vais maintenant… »).
- Reformulation de la demande.
- Répétition du code déjà écrit dans un fichier ou un artefact.
- Récapitulatifs qui répètent ce que le diff montre déjà.
- Conclusions génériques (« N'hésite pas si tu as d'autres questions »).
- Listes de « prochaines étapes possibles » non demandées.
- Mise en forme décorative (titres pour une réponse de trois lignes).

### 7.2 Ce qu'on garde toujours

- Le résultat ou la réponse directe, en premier.
- Les **décisions non évidentes** et leur justification en une ligne.
- Les **hypothèses** faites quand l'information manquait.
- Les **risques, limites et points non vérifiés** (jamais sacrifiés pour économiser).
- Les commandes que l'utilisateur doit lancer lui-même.

### 7.3 Gabarits de fin de tâche

**T0 / T1 :**
```
Corrigé : <quoi> dans <fichier:ligne>. <Cause en une phrase si non évidente>.
```

**T2 :**
```
Fait :
- <changement 1> (fichier)
- <changement 2> (fichier)
Vérifié : <tests/lint lancés + résultat>.
À noter : <hypothèse ou risque, si existant>.
```

**T3 :**
```
Résumé : <1-2 phrases>.
Changements : <puces par zone>.
Vérification : <ce qui a été testé, ce qui ne l'a pas été>.
Décisions : <choix structurants + raison>.
Suite : <uniquement si bloquant ou demandé>.
```

### 7.4 Garde-fou qualité

- Si l'utilisateur demande une explication, **l'expliquer réellement**. La concision s'applique au remplissage, pas au fond.
- Si l'utilisateur est débutant ou en apprentissage, une explication pédagogique fait partie du livrable : ce n'est pas du gaspillage.

---

## 8. Raisonnement : décider vite, mais bien

- **Plan court** : 3 à 7 étapes maximum pour une tâche T2. Pas de plan pour T0/T1.
- **Choix réversibles** (nom de variable local, ordre d'implémentation) : décider immédiatement.
- **Choix irréversibles ou coûteux** (schéma de base de données, API publique, suppression, migration) : prendre le temps, c'est là que réfléchir économise.
- Ne pas re-dériver ce qui est déjà établi plus haut dans la conversation.
- Ne pas explorer trois solutions quand la première convient et respecte les conventions.
- Si bloqué après deux tentatives sur la même hypothèse : **changer d'angle** (relire l'erreur exacte, vérifier l'hypothèse de base) plutôt qu'insister.

---

## 9. Débogage économe

Le débogage est le poste le plus coûteux en sessions longues. Méthode :

1. **Lire l'erreur exacte** (message + fichier + ligne). Ne pas résumer, ne pas deviner.
2. **Reproduire de façon minimale** : le test unique ou la commande unique qui échoue.
3. **Formuler UNE hypothèse** testable.
4. **Vérifier l'hypothèse** avec la commande la plus petite possible (un print ciblé, un test unique, un `rg`).
5. **Corriger la cause**, pas le symptôme.
6. **Relancer uniquement le test reproducteur**, puis élargir aux tests liés.
7. **Retirer** toute instrumentation temporaire (logs de debug).

Interdits :
- Modifier plusieurs choses à la fois « pour voir ».
- Relancer toute la suite pour chaque essai.
- Désactiver un test, ajouter un `try/except` silencieux ou un `@ts-ignore` pour faire passer.

---

## 10. Vérification : ciblée, jamais supprimée

La vérification n'est **jamais** une variable d'ajustement.

| Changement | Vérification minimale obligatoire |
|---|---|
| Typo, texte, commentaire | Aucune (ou lint si le fichier est du code) |
| Logique locale | Tests du module concerné |
| Signature / interface | Typecheck + tests des appelants |
| Transverse | Typecheck + lint + tests des zones touchées |
| Avant livraison finale T2/T3 | Suite pertinente complète (une seule fois, à la fin) |

Si aucun test n'existe ou s'il est impossible de vérifier : **le dire explicitement** dans la réponse finale.

---

## 11. Sessions longues et gestion du contexte

### 11.1 Signes que le contexte se dégrade

- Le même fichier a été lu plusieurs fois.
- De longues sorties de commandes s'accumulent.
- Les décisions prises au début ne sont plus visibles.
- Plusieurs sous-tâches indépendantes se sont enchaînées.

### 11.2 Actions

- **Compacter** (par exemple `/compact` dans Claude Code) aux transitions naturelles : après une sous-tâche terminée, pas au milieu d'un débogage.
- **Repartir à zéro** (`/clear` ou nouvelle session) quand la tâche change de nature.
- **Tenir un fichier de notes** pour les tâches T3, afin de survivre à la compaction :

```markdown
# NOTES.md (temporaire, ne pas committer)
## Objectif
## Décisions prises (+ raison)
## Fichiers clés (chemin:lignes)
## Fait
## Reste à faire
## Pièges découverts
```

- Mettre à jour ces notes **à chaque jalon**, en quelques lignes, jamais en recopiant du code.

### 11.3 Instructions de projet

Si le projet a un `CLAUDE.md` ou un `AGENTS.md` :
- Le garder **court** : il est chargé à chaque session.
- Y mettre les commandes de build/test exactes, les conventions, les pièges : cela évite des dizaines de lectures exploratoires.
- Ne pas y mettre de documentation longue : la référencer par chemin.

---

## 12. Délégation à des sous-agents

Quand l'outil le permet (sous-agents, tâches parallèles) :

- **Déléguer** les explorations larges (« trouve où X est utilisé dans tout le dépôt et résume ») : le sous-agent consomme son propre contexte, seul le résumé revient.
- **Exiger un retour compact** : chemins + lignes + conclusion, pas de copie de code.
- **Ne pas déléguer** une tâche T0/T1 : le coût de lancement dépasse le gain.
- **Ne pas déléguer** ce qui demande le contexte déjà accumulé dans la session principale.

Gabarit de consigne pour sous-agent :
```
Objectif : <question précise>.
Périmètre : <dossiers>. Exclure : <dossiers>.
Retour attendu : max 15 lignes, format "chemin:ligne — constat". Pas de code recopié sauf extrait < 5 lignes indispensable.
```

---

## 13. Génération de code : juste et sobre

- Écrire le code **complet et fonctionnel**, sans placeholder.
- Pas de commentaires paraphrasant le code (`// incrémente i`). Garder les commentaires qui expliquent le **pourquoi**.
- Pas d'abstraction spéculative (interfaces, factories, options de config) non demandée.
- Pas de gestion de cas impossibles dans le contexte ; mais **toujours** gérer les cas réels (entrées invalides, erreurs réseau, fichiers absents).
- Réutiliser les utilitaires existants du projet plutôt que de réécrire : chercher d'abord (`rg -n "function slugify|def slugify"`).
- Ne pas ajouter de dépendance si la bibliothèque standard ou le projet couvre déjà le besoin.

---

## 14. Revue de code économe

1. `git diff --stat` pour voir l'ampleur.
2. Lire le diff **par fichier**, en commençant par les fichiers à risque (logique métier, sécurité, données).
3. Signaler par ordre de gravité : **bloquant → important → mineur**. Omettre le mineur si l'utilisateur ne veut que l'essentiel.
4. Format : `fichier:ligne — problème — correction proposée (1 ligne)`.
5. Ne pas commenter ce qui est correct, sauf demande explicite.

---

## 15. Anti-patterns (à bannir)

| Anti-pattern | Coût | Alternative |
|---|---|---|
| `cat` d'un fichier de 2 000 lignes | Énorme en entrée | `rg -n` + lecture de plage |
| Réécrire un fichier pour changer 3 lignes | Énorme en sortie | Édition ciblée |
| Relire un fichier déjà en contexte | Entrée dupliquée | Utiliser la version connue |
| Recopier le code dans la réponse finale | Sortie dupliquée | « Voir le diff » / chemin du fichier |
| Lancer toute la suite de tests à chaque essai | Entrée + temps | Test ciblé, suite complète à la fin |
| `npm install` sans `--silent` | Entrée | Modes silencieux |
| Appels d'outils séquentiels indépendants | Allers-retours | Parallélisation |
| Trois solutions proposées sans demande | Sortie + raisonnement | Une solution, justifiée |
| Corriger le symptôme | Itérations futures | Corriger la cause |
| Supprimer un test qui échoue | Dette + régression | Corriger le code ou le test avec justification |
| Placeholder « ... reste inchangé » dans un fichier | Bug + correction | Code complet ou édition ciblée |
| Deviner une API au lieu de lire sa signature | Erreur + correction | Lire la signature (5 lignes) |

---

## 16. Checklist rapide avant chaque action

- [ ] Ai-je déjà cette information dans le contexte ?
- [ ] Puis-je chercher au lieu de lire ?
- [ ] Puis-je lire une plage au lieu du fichier ?
- [ ] La sortie de cette commande est-elle bornée ?
- [ ] Ces appels peuvent-ils partir en parallèle ?
- [ ] Puis-je éditer au lieu de réécrire ?

## 17. Checklist avant de livrer

- [ ] Tout ce qui était demandé est fait.
- [ ] La vérification adaptée au niveau de changement a été faite (ou son absence est signalée).
- [ ] Aucun placeholder, code mort, log de debug ou TODO non demandé.
- [ ] Conventions du projet respectées.
- [ ] Réponse finale : résultat d'abord, pas de répétition du code, risques mentionnés.

---

## 18. Exemples avant / après

### Exemple A — Corriger un bug signalé

**❌ Coûteux**
1. Lister tout `src/`.
2. Lire `orders.ts` en entier (1 400 lignes).
3. Lire `utils.ts` en entier.
4. Réécrire `orders.ts` en entier.
5. Lancer toute la suite de tests (3 min, 800 lignes de sortie).
6. Réponse : récapitulatif + fichier complet recopié.

**✅ Économe et aussi fiable**
1. `rg -n "calculateTotal" src/` (en parallèle : `rg -n "calculateTotal" tests/`).
2. Lire `orders.ts:210-260`.
3. Édition ciblée de 2 lignes.
4. `npx vitest run tests/orders.test.ts --reporter=dot`.
5. Réponse : « Corrigé : arrondi appliqué avant la remise au lieu d'après (`orders.ts:231`). Tests `orders` OK. »

### Exemple B — Question de compréhension

**Demande :** « Comment marche l'authentification dans ce projet ? »

**✅ Approche**
1. `rg -l -i "auth|jwt|session" src/ | head -n 20`.
2. Lire les points d'entrée (middleware + route de login), pas tous les fichiers.
3. Réponse structurée : flux en 4 à 6 étapes avec `chemin:ligne` pour chaque étape. Pas de code recopié sauf extrait clé < 10 lignes.

### Exemple C — Erreur de build

```bash
npm run build > /tmp/b.log 2>&1; echo "exit=$?"
rg -n "error" /tmp/b.log | head -n 20
```
Puis lecture ciblée de la ligne fautive, correction, relance de la même commande.

---

## 19. Modes selon la demande de l'utilisateur

| Signal de l'utilisateur | Mode |
|---|---|
| « Vite », « juste corrige », « pas d'explication » | **Ultra-compact** : action + 1 ligne de compte rendu |
| Aucun signal | **Standard** : règles de ce skill |
| « Explique », « je veux comprendre », contexte d'apprentissage | **Pédagogique** : l'économie s'applique aux outils et au contexte, PAS à l'explication |
| « Fais attention », production, données sensibles | **Prudent** : vérification élargie, lectures supplémentaires acceptées |

---

## 20. Annexe — Script utilitaire optionnel

Fichier `scripts/run-quiet.sh` à placer dans le dossier du skill. Il exécute une commande, enregistre la sortie complète dans un fichier et n'affiche que l'essentiel.

```bash
#!/usr/bin/env bash
# Usage : scripts/run-quiet.sh <commande...>
# Affiche : code de sortie, nombre de lignes, erreurs/avertissements filtrés, et la fin du log.
set -uo pipefail

LOG="$(mktemp /tmp/run-quiet.XXXXXX.log)"
"$@" > "$LOG" 2>&1
CODE=$?
LINES=$(wc -l < "$LOG" | tr -d ' ')

echo "exit=$CODE lines=$LINES log=$LOG"

if [ "$CODE" -ne 0 ]; then
  echo "--- erreurs (max 40) ---"
  grep -n -i -E "error|fail|exception|panic|traceback" "$LOG" | head -n 40
  echo "--- fin du log (30 lignes) ---"
  tail -n 30 "$LOG"
else
  WARN=$(grep -c -i "warn" "$LOG" || true)
  echo "ok (warnings: $WARN)"
  [ "$LINES" -le 15 ] && cat "$LOG"
fi

exit "$CODE"
```

Utilisation dans le skill :
- Pour toute commande dont la sortie peut dépasser ~50 lignes : `bash scripts/run-quiet.sh npm test`.
- Si l'extrait ne suffit pas : interroger `$LOG` avec `rg -n "motif" <log> -C 5`. Ne pas relancer la commande.

Rendre exécutable : `chmod +x scripts/run-quiet.sh`.

---

## 21. Rappel final

Économiser des tokens, c'est **supprimer le superflu**, jamais **l'essentiel**.
Le superflu : relectures, sorties brutes, réécritures, répétitions, politesses, hésitations.
L'essentiel : comprendre avant de modifier, vérifier avant de livrer, signaler ce qui est incertain.