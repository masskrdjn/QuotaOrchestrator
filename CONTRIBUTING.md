# Modifier et maintenir QuotaOrchestrator

Ce document est le point d'entrée pour les prochaines modifications du dépôt.
`AGENTS.md` contient le routage ; ce guide décrit la maintenance du plugin.

## Versionner chaque évolution

Chaque évolution livrable, y compris une correction, une documentation ou une
modification des consignes, doit augmenter la version sans attendre une demande
de l'utilisateur. La source de vérité est le champ `version` de
`plugins/quota-orchestrator/.codex-plugin/plugin.json`; le même numéro doit
figurer dans `plugins/quota-orchestrator/.claude-plugin/plugin.json`, dans
`.antigravity-plugin/plugin.json` et dans `vibe/plugin.json`.

- **PATCH** : correction compatible, documentation ou maintenance sans nouvelle
  capacité. Exemple : `0.9.0` → `0.9.1`.
- **MINOR** : nouvelle capacité, nouveau rôle ou nouveau routage compatible.
  Exemple : `0.8.5` → `0.9.0` pour l'intégration de Terra.
- **MAJOR** : changement incompatible du contrat public ; documenter la rupture
  et la migration avant de le livrer.

Une évolution cohérente reçoit une seule nouvelle version, même si elle comporte
plusieurs modifications et validations. Les ajustements du même lot non publié
restent dans cette version. Ne jamais modifier une version déjà publiée sous le
même numéro. La proposition `0.8.6`, non publiée, est regroupée dans la `0.9.0`.

À chaque évolution : modifier les quatre manifestes, synchroniser la version
courante dans les deux README, compléter `CHANGELOG.md` avec la date et les
changements, puis exécuter les validations pertinentes. Conserver les anciens
numéros dans les fixtures, empreintes et notes historiques : aucun remplacement
global.
La version du client simulé des tests natifs n'est pas la version du plugin.

Distinguer « préparée localement », « commitée », « poussée » et « publiée ».
Un numéro modifié ne prouve aucune étape suivante. En revanche, **chaque mise à
jour poussée sur le dépôt doit toujours être publiée** : dès qu'une évolution
est commitée et poussée, reconstruire les archives Antigravity et Vibe, créer
et pousser le tag Git `vX.Y.Z`, puis publier la GitHub Release correspondante
avec les archives `dist/quota-orchestrator-antigravity-X.Y.Z.zip` et
`dist/quota-orchestrator-vibe-X.Y.Z.zip`. Un tag Git seul ne crée pas une
GitHub Release ; créer et publier une release distincte pour chaque nouvelle
version, sans jamais réutiliser une release ou un tag existant.

## Publier une version

À exécuter systématiquement lors de chaque mise à jour poussée, après validation :

1. Construire les archives déterministes avec
   `python scripts/build_antigravity_bundle.py` et
   `python scripts/build_vibe_bundle.py`. Le premier met à jour
   `.antigravity-plugin/marketplace.json` avec la version, l'URL et l'empreinte
   SHA-256 de son bundle. Le second crée l'archive du plugin Vibe.
2. Commiter et pousser le commit complet, puis créer et pousser le tag Git
   annoté `vX.Y.Z` sur ce commit.
3. Créer et publier une GitHub Release à partir de ce tag et joindre
   `dist/quota-orchestrator-antigravity-X.Y.Z.zip` et
   `dist/quota-orchestrator-vibe-X.Y.Z.zip`.
4. Vérifier que la release et ses archives sont visibles sur GitHub et que
   `.antigravity-plugin/marketplace.json` référence bien l'archive Antigravity
   et son empreinte. Vérifier aussi que l'installateur Vibe télécharge son
   archive depuis cette release.

Ne pas considérer la création du tag comme la publication de la release.

## Carte du projet et synchronisation

| Fichiers | Responsabilité et règle |
|---|---|
| `AGENTS.md` | Consignes courtes de l'hôte. Copie identique dans `plugins/quota-orchestrator/templates/AGENTS.md`. La section maintenance ne concerne que le dépôt source. |
| `.codex/config.toml` | Configuration de secours. Copie identique dans `plugins/quota-orchestrator/templates/.codex/config.toml`. Respecter le modèle racine choisi par l'utilisateur. |
| `.codex/agents/*.toml` | Contrats, modèles et efforts des rôles. Synchroniser fichiers et contenu avec `plugins/quota-orchestrator/templates/.codex/agents/`. |
| `.agents/skills/quota-orchestrator/SKILL.md` | Politique locale française. Copie identique dans `plugins/quota-orchestrator/templates/.agents/skills/quota-orchestrator/SKILL.md`. |
| `plugins/quota-orchestrator/codex-skills/quota-orchestrator/SKILL.md` | Skill Codex en anglais avec setup et secours. Adapter les règles équivalentes ; ce n'est pas une copie littérale du skill français. |
| `plugins/quota-orchestrator/codex-skills/quota-orchestrator-setup/` | Installation manuelle et reprise après conflit ; actualiser si les commandes ou garanties changent. |
| `install.py` | Installateur Codex du dépôt ; `SOURCE` est la racine. |
| `plugins/quota-orchestrator/scripts/install.py` | Installateur Codex embarqué ; `SOURCE` est `plugins/quota-orchestrator/templates`. Même logique, seule cette affectation diffère. |
| `plugins/quota-orchestrator/hooks/reconcile.py` | Réconciliation locale au démarrage, empreintes, verrou et sauvegardes. État sous `PLUGIN_DATA`, ou `CODEX_HOME/.codexskills-data` pour préserver les installations existantes. Aucun téléchargement de version. |
| `plugins/quota-orchestrator/hooks/check_delegation.py` | Refuse les couples modèle/effort identiques et les paramètres indéterminables avant création d'un agent. |
| `plugins/quota-orchestrator/hooks/codex-hooks.json` | Déclaration des hooks Codex ; une modification peut nécessiter une nouvelle confiance dans l'application. |
| `plugins/quota-orchestrator/.codex-plugin/plugin.json` | Version et présentation du plugin Codex. Actualiser listes et nombres de rôles quand ils changent. |
| `.agents/plugins/marketplace.json` | Catalogue Codex local pointant vers le paquet commun. Ne pas inventer un champ de version supplémentaire. |
| `.claude-plugin/marketplace.json` | Catalogue Claude Code ; il pointe vers le même dossier que celui de Codex. |
| `.claude-plugin/marketplace.json` et `plugins/quota-orchestrator/.claude-plugin/plugin.json` | Catalogue Claude Code et manifeste du paquet commun ; synchroniser son nom et sa version avec le manifeste Codex. |
| `plugins/quota-orchestrator/claude/` | Skill, hook, réglages, installateur classique, tests, documentation et outils de mesure Claude Code. Garder les composants Codex hors des emplacements découverts par défaut par Claude Code. |
| `plugins/quota-orchestrator/agents/` | Cinq agents chargés par Claude Code en mode plugin ; leurs copies dans `claude/.claude/agents/` restent synchronisées pour l’installation classique. |
| `.antigravity-plugin/plugin.json`, `agents/`, `rules/`, `skills/`, `hooks.json`, `scripts/check_delegation.py`, `scripts/check_updates.py`, `scripts/delegate_external.py`, `scripts/env_preflight.py` | Plugin natif Google Antigravity à la racine du dépôt (`agy plugin install https://github.com/masskrdjn/QuotaOrchestrator` ou `.`). Synchroniser `version` avec les manifestes Codex et Claude Code, et garder `scripts/delegate_external.py` et `scripts/env_preflight.py` identiques à leurs copies sous `plugins/quota-orchestrator/scripts/` ; valider via `agy plugin validate .` et sur l'archive via `agy plugin validate --strict`. |
| `.antigravity-plugin/marketplace.json` et `scripts/build_antigravity_bundle.py` | Catalogue Antigravity (`source.url` HTTPS + `source.sha256`) et empaqueteur `.zip` déterministe. |
| `vibe/plugin.json`, `vibe/skills/route/SKILL.md`, `scripts/install_vibe.py`, `scripts/build_vibe_bundle.py` | Plugin Vibe expérimental et archive de release GitHub. L’installateur télécharge l’archive versionnée et conserve les installations personnalisées. |
| `README.md`, `README.fr.md` | Hub utilisateur multi-plateformes (Codex, Claude Code, Antigravity, Vibe) en anglais et français ; garder version courante, rôles, installation et liens vers les guides cohérents. |
| `plugins/quota-orchestrator/codex/README.md`, `README.fr.md` | Guide complet spécifique à Codex (modèles, tarifs, profils de secours, installation manuelle, surcoût mesuré et contrats). |
| `fixtures/release_*/` | Sources historiques des migrations, à préserver. |
| `test_install.py`, `test_reconcile.py`, `tests/` | Tests d'installation, de réconciliation, du garde-fou et de distribution. |

Aucune génération automatique ne synchronise les copies pendant une modification.
Les tests de distribution signalent leurs écarts.

## Faire évoluer les rôles et modèles

Définir le besoin, le périmètre, les critères d'acceptation et la validation avant
de choisir le modèle. Le nom d'un rôle ne lui accorde aucun outil ou permission.
Les paramètres effectifs du runtime priment sur les intentions du profil.

Pour un nouveau modèle, vérifier capacités, prix, efforts et disponibilité sur
des sources officielles actuelles. Documenter URLs, date et inconnues. Distinguer
API et Codex, coût par token et coût complet, effort demandé et effort appliqué.

Un rôle ajouté concerne ses deux profils, les deux `AGENTS.md`, les skills
français et anglais, les README, les listes et nombres du manifeste et les
fichiers attendus dans les tests. L'installateur découvre les profils par glob :
aucun registre manuel dans `config.toml` n'est à compléter.

Les profils couvrent exploration (`scout`), recherche (`researcher`), validation
(`runner`), implémentation (`builder_luna`, `builder`), cadrage (`strategist`),
architecture (`architect`), vision (`visual_operator`) et rédaction (`writer`).
Avec les deux variantes facultatives `scout_complex` et `researcher_complex`,
il existe onze fichiers de profil, dont neuf profils standard.

## Préserver les installations existantes

Un fichier connu peut être mis à niveau avec sauvegarde ; un fichier personnalisé
ou inconnu est conservé avec avertissement. Les blocs gérés de `AGENTS.md` ont
leurs propres empreintes. Ne jamais enregistrer un fichier personnalisé comme
ancienne distribution pour forcer son remplacement.

Avant de modifier un fichier distribué d'une version publiée :

1. Préserver son contenu authentique dans une nouvelle fixture si nécessaire.
   Ne jamais réécrire les fixtures existantes ni reconstruire l'ancien contenu
   depuis un fichier déjà modifié.
2. Enregistrer les empreintes nécessaires dans les deux installateurs : SHA-256
   après normalisation CRLF vers LF. Pour un bloc, suivre le découpage exact et
   la normalisation de `_merge_agents`.
3. Tester projet et global : mise à niveau, sauvegardes exactes, conservation
   des personnalisations et deuxième passage sans modification.

La `0.9.0` reconnaît déjà les fichiers de `0.8.5`. Une future évolution de fichiers
publiés en `0.9.0` devra reconnaître ceux-ci à son tour. Ne pas fabriquer une
migration depuis une version intermédiaire jamais distribuée.

## Validation

Python 3.11 ou supérieur est requis. Depuis la racine :

```powershell
python -m unittest discover -s tests -p '*_test.py'
python test_install.py
python test_reconcile.py
agy plugin validate .
python scripts/build_antigravity_bundle.py --check
python scripts/build_vibe_bundle.py --check
git diff --check
```

Les commandes complémentaires de validation Claude Code figurent dans le [guide Claude Code](plugins/quota-orchestrator/claude/README.fr.md#mettre-à-jour-et-valider-une-livraison).

`tests/distribution_test.py` contrôle versions, copies et parité des installateurs.
Pour un changement uniquement documentaire, ces contrôles de cohérence et
`git diff --check` suffisent. Pour des profils, templates, installateurs ou hooks,
exécuter les trois suites Python. Une modification ultérieure n'invalide que les
validations qu'elle peut affecter ; ne pas répéter les autres sans raison.

Les tests natifs facultatifs requièrent `CODEX_GUARD_TEST_BINARY`, chemin de
l'exécutable Codex. Ils utilisent des réponses simulées et un environnement
jetable ; sans la variable, ils sont ignorés. Les tests hors ligne ne mesurent
pas les performances réelles des modèles. Rapporter codes de sortie, preuve
d'achèvement, tests réussis et tests ignorés.

Un refus de permissions sur un dossier temporaire est un problème d'environnement,
à diagnostiquer via les mécanismes d'autorisation de l'hôte, sans contourner le
bac à sable. Ne pas utiliser le vrai `CODEX_HOME` pour tester : les suites créent
des installations jetables. Ne pas modifier le cache installé à la place de la
source du dépôt.

## Clôture

Examiner le diff et les nouveaux fichiers, retirer les scripts temporaires de
la tâche, vérifier version, changelog, copies, migrations et tests concernés.
Rapporter ce qui a changé, les validations, les limites et l'état réel de
publication. Après une mise à jour installée, une nouvelle conversation charge
les profils.

Les outils locaux de mesure sont en partie ignorés par Git ; ne pas présenter
leurs chiffres comme une mesure reproductible de la révision sans leur harnais.
La règle `test_*.py` de `.gitignore` ignore les nouveaux tests racine : ajouter
les nouveaux tests versionnés sous `tests/` avec le suffixe `_test.py`.
Les deux tests racine existants restent suivis par Git.
