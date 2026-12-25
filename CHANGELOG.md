# Historique des évolutions

La version courante est définie dans le manifeste du plugin. Voir
[CONTRIBUTING.md](CONTRIBUTING.md) pour les règles de version et de maintenance.
Les fixtures conservent les anciennes sources ; cet historique ne reconstitue
pas les changements des versions précédentes.

## 0.22.0 — 2026-12-26

- Nouveau preflight temporaire sans état `env_preflight.py`
  (`plugins/quota-orchestrator/scripts/env_preflight.py` et copie synchronisée
  `scripts/env_preflight.py` pour Antigravity), branché en hook `PreToolUse`
  sur Antigravity (`run_command`), Codex (`exec_command`, `shell_command`,
  `shell`, `Bash`) et Claude Code (`Bash`).
- Avant l'exécution d'une commande de tests (`unittest`, `pytest`,
  `test_*.py`/`*_test.py`, `npm`/`pnpm`/`yarn`/`bun test`, `cargo`/`go`/
  `dotnet`/`playwright`/`mix`/`mvn`/`gradle`, etc.), vérifie le cycle
  `mkdtemp → write → read → list → unlink → rmdir` dans le dossier temporaire
  actif, sans état sur disque, sans écrire dans le workspace et sans
  contourner le bac à sable.
- En cas d'échec, bloque immédiatement avec un diagnostic concis sur une ligne
  (étape fautive, chemin, variables `TEMP`/`TMP`/`TMPDIR`, indication
  « hors du workspace courant » si applicable, erreur OS). Désactivable via
  `QUOTA_ORCHESTRATOR_DISABLE_ENV_PREFLIGHT=1`.
- Empaquetage Antigravity (`scripts/build_antigravity_bundle.py`) mis à jour
  pour inclure `scripts/env_preflight.py` (mode exécutable `0o755`), sans
  modifier `AGENTS.md` ni les profils `runner`.

## 0.21.1 — 2026-12-22

- Antigravity : exposition de `delegate_external.py` directement sous
  `scripts/delegate_external.py` (copie synchronisée avec
  `plugins/quota-orchestrator/scripts/delegate_external.py`) au lieu du chemin
  imbriqué `plugins/quota-orchestrator/scripts/delegate_external.py` dans le
  bundle `.zip` et les installations locales.
- Skill `skills/external-delegation/SKILL.md` aligné sur
  `../../scripts/delegate_external.py` (identique aux plugins Codex et Vibe),
  supprimant le risque de « déduplication » mentale du segment répété
  `plugins/quota-orchestrator/` à la lecture.
- Empaquetage Antigravity (`scripts/build_antigravity_bundle.py`) : droits
  exécutables `0o755` désormais appliqués automatiquement sur
  `scripts/delegate_external.py` dans l'archive `.zip`, contrôlés par
  `tests/antigravity_plugin_test.py` et `tests/distribution_test.py`.

## 0.21.0 — 2026-12-21

- Claude Code : `opus` et `sonnet` désignent Opus 5.6 et Sonnet 5.6 à partir du
  CLI 2.1.354. Tarifs inchangés ; efforts des rôles conservés, sans optimum
  mesuré sur ces versions. `modelSettings` couvre les 5.6 et garde les 5.5.
- Opus 5.6 exige 30 jours de rétention : repli documenté sur Opus 5.5 sous ZDR
  pour la racine, `architect`, l'escalade de `builder` et la délégation externe.
- Délégation externe : cibles `claude` actualisées. Les identifiants `agy`
  restent en 5.5, seules versions Claude listées par `agy models` ce jour.
- Exporteur de coûts : ajout des tarifs 5.6. Une version mineure inconnue n'est
  plus chiffrée au tarif d'une version antérieure (Opus 5.6 l'était à 5/25 $ au
  lieu de 4/20 $) ; elle rend le rapport incomplet. Lecture de cache de Fable 5
  corrigée de 0,25 à 1 $ par million de tokens.
- Corrections : tarif d'escalade d'`architect` vers Fable 5.2 (8/40 $, et non
  10/50 $), résolution de `sonnet` chez les fournisseurs tiers et version
  périmée retirée du README du paquet commun.

## 0.20.0 — 2026-12-19

- Vibe devient une cible pour le rôle externe `security_auditor` avec
  `mistral-5-nano`. Le script réutilise la connexion du CLI sans exiger
  de clé supplémentaire. Le rôle analyse les extraits fournis dans un dossier
  temporaire, en un tour, sans repli. Il rejette les événements d’outil.
- Test de connexion réussi avec Vibe 3.2.7 et Nano. Une demande d’écriture
  simulée a été refusée par la politique d’approbation du CLI.

## 0.19.1 — 2026-12-18

- Correction de la description YAML des trois skills `external-delegation` :
  Mistral Vibe est désormais indiqué comme hôte uniquement (et non cible de
  délégation).
- Empaquetage Vibe déterministe multiplateforme (`build_vibe_bundle.py`) :
  normalisation CRLF → LF, droits `0o755` sur `scripts/delegate_external.py`,
  et nettoyage des fins de ligne mixtes dans les fichiers Vibe.
- Durcissement de `scripts/install_vibe.py` : validation stricte du format
  `X.Y.Z`, rejet des entrées zip dupliquées, détection des fichiers
  supplémentaires et liens symboliques dans une installation existante,
  exclusion mutuelle `--archive` / `--local`, et normalisation LF cohérente
  entre installation locale et archive de release.
- Tests et documentation : suppression de l’écriture dans `dist/` pendant
  `tests/vibe_plugin_test.py`, contrôle du nom Vibe et du tag d’installation
  dans les README via `tests/distribution_test.py`, ajout de la commande
  macOS/Linux, de l’arborescence Vibe et de `build_vibe_bundle.py --check`
  dans les deux README, et mise à jour de `CONTRIBUTING.md` et `docs/diagrams/`.

## 0.19.0 — 2026-12-18

- Plugin expérimental Mistral Vibe en tant qu’hôte. Le skill
  `/quota-orchestrator:route` utilise le script partagé avec `--candidates vibe`.
  Les cibles et les replis des autres hôtes restent inchangés.
- Archive Vibe de release et installateur téléchargeable depuis GitHub, sans
  clone local obligatoire, écrasement d’une installation différente ni
  modification de la configuration Vibe.

## 0.18.0 — 2026-12-18

- Routage Antigravity et délégation externe depuis les trois hôtes vers Gemini
  Helium pour les validations, recherches et corrections délimitées. Hydrogen
  reste un repli explicite. Neon et Carbon conservent leurs rôles complexes.
- Retrait de Gemini 3.8 Flash des recommandations, absent de `agy models` sur
  le compte vérifié. Les sept profils natifs et le choix de la racine restent
  inchangés. Le guide Antigravity distingue efforts CLI, tarifs API et quotas.

## 0.17.2 — 2026-12-17

- Augmentation du délai par défaut (`--timeout`) de
  `plugins/quota-orchestrator/scripts/delegate_external.py` de `120` à `600`
  secondes (10 minutes) afin d'éviter d'interrompre les CLI externes en plein
  travail autonome.
- Ajout de consignes explicites dans les trois copies du skill
  `external-delegation` (`skills/external-delegation/SKILL.md`,
  `plugins/quota-orchestrator/codex-skills/external-delegation/SKILL.md` et
  `plugins/quota-orchestrator/claude/.claude/skills/external-delegation/SKILL.md`)
  et dans les README pour dimensionner `--timeout` largement (≥ 300 s pour une
  revue ciblée, 600 s pour un audit ou un effort élevé, 900 s+ pour un lot
  `write` ou un audit massif) et conserver un délai de commande hôte supérieur
  à `--timeout`.

## 0.17.1 — 2026-12-14

- Suppression de l’option incompatible avec les modes `plan` et `accept-edits`
  d’Antigravity. Une réponse signalant un mode ignoré est rejetée.
- Conservation d’un extrait de `stderr` pour les réponses vides des quatre CLI.
  Un refus de permission sans terminal d’`agy` renvoie `permission_denied` sans
  mise en pause. Le skill précise comment formuler les missions sans commande.

## 0.17.0 — 2026-12-12

- Passage du profil Codex `architect` à GPT-6.3 Astra en `low`. Les installateurs
  reconnaissent les fichiers et blocs Codex de 0.16.2 et préservent les personnalisations.
- Choix du canal externe avant les profils natifs pour les audits autonomes
  multi-composants, les revues indépendantes justifiées et les lots sous pression
  de quota. La commande locale `--candidates HOST` filtre les CLI installés.
- Le script refuse les délégations imbriquées lorsque le marqueur d'environnement
  est transmis. Les nouvelles quarantaines ne conservent plus les erreurs brutes.
  Les anciennes entrées restent sur disque jusqu'à suppression ou remplacement.

## 0.16.2 — 2026-12-08

- Retrait de l'option `--ephemeral` des commandes `codex exec` dans
  `plugins/quota-orchestrator/scripts/delegate_external.py` (modes `read` et
  `write`) afin que Codex persiste ses journaux `rollout-*.jsonl` sur disque
  comme Claude Code, Grok Build et Antigravity CLI, rendant les délégations
  externes Codex visibles par les outils d'analyse locale (ex. OhMyTokens).
- Ajout d'assertions de non-régression dans `tests/external_delegation_test.py`
  vérifiant l'absence de `--ephemeral` et `--no-session-persistence`, et mise à
  jour de la formulation correspondante dans les trois copies de
  `external-delegation/SKILL.md`.

## 0.16.1 — 2026-11-30

- Ajustement ciblé des seuils de délégation Antigravity (`rules/AGENTS.md`,
  `skills/quota-orchestrator/SKILL.md`, `agents/runner.md`,
  `agents/builder-flash.md`) :
  - ajout d'un point de re-triage après diagnostic ou planification pour éviter
    que le contexte racine (`Neon`/`Carbon`) n'enfle sur les longues sessions ;
  - déclenchement explicite de `runner` (`flash_lite`) pour les suites de tests
    complètes/longues, matrices d'au moins 3 commandes (ex. lint + build +
    tests) ou logs verbeux ;
  - cadrage de `builder-flash` (`flash`) sur les lots multi-fichiers
    substantiels (>= 4 fichiers ou mécaniques bornés) à contrat, interfaces et
    tests explicites, afin d'éviter les reprises coûteuses par la racine.
- Synchronisation des versions dans `.antigravity-plugin/README*.md`.

## 0.16.0 — 2026-11-28

- Intégration de règles généralistes de délégation vers un CLI externe
  (`external-delegation` / `delegate_external.py`) dans les consignes hôtes
  de toutes les plateformes (`AGENTS.md`, `rules/AGENTS.md`,
  `plugins/quota-orchestrator/claude/CLAUDE.md`).
- Activation par défaut de `external-delegation` pour les CLI installés (sauf
  restriction explicite de l'utilisateur ou contrainte de confidentialité/ZDR)
  dans les trois copies du skill.
- Ajout d'une exclusion automatique générique des CLI indisponibles (cache local
  de quarantaine `~/.quota-orchestrator/cli-health.json` sur quota épuisé,
  authentification manquante, restriction de forfait ou de modèle), avec bascule
  automatique (`--auto-fallback`, `--exclude-provider`), inspection (`--health`),
  réinitialisation (`--reset-health`) et contournement ponctuel
  (`--ignore-cooldown`).
- Ajout des empreintes de migration `0.15.1` de `AGENTS.md` dans `install.py`
  et `plugins/quota-orchestrator/scripts/install.py`.
- Cartographie du routage, des intégrations natives et de la délégation externe.

## 0.15.1 — 2026-11-24

- Remplacement de `gemini-4-argon` (en cours de décommissionnement) par
  `gemini-4-carbon` (`gemini-4-carbon-{low,medium,high}`, désormais disponible
  pour tous) dans la partie Google Antigravity du plugin (`rules/AGENTS.md`,
  `skills/quota-orchestrator/SKILL.md`, `.antigravity-plugin/README*.md`,
  `README*.md`) ainsi que dans les trois copies du skill `external-delegation`.
- Clarification de la politique de publication (`CONTRIBUTING.md`, `AGENTS.md`) :
  chaque mise à jour poussée sur le dépôt publie systématiquement son tag Git
  `vX.Y.Z` et sa GitHub Release avec l'archive Antigravity `.zip`.

## 0.15.0 — 2026-11-21

- Codex, Claude Code et Antigravity embarquent une délégation externe
  facultative vers les CLI Codex, Claude Code, Grok Build et Antigravity.
  Le script commun retourne la réponse ou l'erreur en JSON.
- Ajout des règles d'orchestration multi-CLI dans `external-delegation`
  (adéquation modèle/effort, préservation du cache chaud sur boucle d'outils
  autonome, seuils de contexte 100k/200k/272k/1M et compensation d'effort en
  repli) ainsi que du mode `--mode {read,write}` borné à l'espace de travail,
  des chaînes de repli ordonnées (`--fallback`) sans relance après timeout, et
  de la détection des modèles exposés par l'abonnement (`--list-models`,
  `--check-models`, incluant les modèles Claude hébergés sur `agy` payant et
  les restrictions des comptes Grok gratuits ou Claude sans Fable).
- Codex exécute une session éphémère (`read-only` ou `workspace-write`) et
  transmet son dernier message. Codex et Claude Code lisent la mission sur
  l'entrée standard. Grok lit un fichier temporaire UTF-8 sans BOM.
- Claude Code et Antigravity désactivent l'expansion des commandes slash
  pour les missions. Antigravity reçoit son propre délai d'arrêt.
- Sous Windows, le script résout les shims npm de Codex, Claude Code et Grok.
  Il distingue un CLI introuvable d'une erreur de lancement.

## 0.14.2 — 2026-11-21

- Le catalogue Antigravity synchronise maintenant son champ `version` avec les
  trois manifestes hôtes. Sans ce champ, `agy` ignorait le plugin du catalogue.
- Le générateur de bundle vérifie également cette version et les guides de
  publication Antigravity utilisent la version courante.

## 0.14.1 — 2026-11-21

- Documentation de publication clarifiée : chaque version publiée doit avoir
  un tag Git correspondant et une GitHub Release distincte avec le bundle
  Antigravity attendu par le catalogue.

## 0.14.0 — 2026-11-21 (préparée localement)

- Ajout d'un hook `SessionStart` pour Google Antigravity (`hooks.json` et
  `scripts/check_updates.py`) vérifiant la disponibilité d'une version plus
  récente de QuotaOrchestrator sur GitHub avec un cache TTL de **2 heures**
  (timeout réseau de 2 s, fail-open hors-ligne, notification non bloquante via
  `systemMessage`, désactivable avec `QUOTA_ORCHESTRATOR_DISABLE_UPDATE_CHECK=1`).
- Intégration de `scripts/check_updates.py` dans l'archive déterministe
  Antigravity (`scripts/build_antigravity_bundle.py`) et ajout de la suite de
  tests hors-ligne `AntigravityUpdateCheckTest` dans
  `tests/antigravity_plugin_test.py`.

## 0.13.1 — 2026-11-21 (préparée localement)

- Refonte complète des README racine (`README.md`, `README.fr.md`) en un hub
  multi-plateformes équilibré couvrant Codex, Claude Code et Google Antigravity
  (tableau comparatif des plateformes, démarrages rapides dédiés, politique
  commune, correspondance des rôles, limites de sécurité et structure du dépôt).
- Extraction de la documentation détaillée spécifique à Codex dans
  `plugins/quota-orchestrator/codex/README.md` et `README.fr.md`, en symétrie
  avec `plugins/quota-orchestrator/claude/README*.md` et
  `.antigravity-plugin/README*.md`.
- Alignement des sous-README (`plugins/quota-orchestrator/README.md`,
  `.antigravity-plugin/README*.md`, `plugins/quota-orchestrator/claude/README*.md`) :
  liens croisés entre guides, version courante synchronisée (`0.13.1`) et ajout
  des sections politique de routage / validation dans le guide Antigravity.

## 0.13.0 — 2026-11-21 (préparée localement)

- Ajout du support natif Google Antigravity à la racine du dépôt
  (`.antigravity-plugin/plugin.json`, `agents/`, `rules/`, `skills/`,
  `hooks.json`, `assets/logo.png`, documentation bilingue `.antigravity-plugin/README*.md`),
  permettant l'installation directe par `agy plugin install https://github.com/masskrdjn/QuotaOrchestrator`
  ou `agy plugin install .` sans sous-chemin ni collision avec Codex ou Claude Code.
- Orchestration complète des modèles Google Gemini dans Antigravity :
  sept sous-agents natifs (`runner` sur `flash_lite` ; `scout`, `researcher` et
  `builder-flash` sur `flash` ; `builder`, `strategist` et `architect` sur
  `pro`), règles toujours actives (`rules/AGENTS.md`) et skill à la demande
  (`skills/quota-orchestrator/SKILL.md`) couvrant `gemini-3.8-flash-*`,
  `gemini-4-hydrogen-*`, `gemini-4-neon-*` et `gemini-4-argon-*` pour `swarm`
  et `agy --model`.
- Ajout d'un garde-fou `PreToolUse` (`hooks.json` et `scripts/check_delegation.py`)
  refusant les délégations redondantes au même modèle et même effort que la
  racine sur `invoke_subagent` et `swarm`, ainsi que la suite de tests
  `tests/antigravity_plugin_test.py`, le catalogue `.antigravity-plugin/marketplace.json`
  (`source.url` HTTPS + `source.sha256`) et le script d'empaquetage déterministe
  `scripts/build_antigravity_bundle.py`.

## 0.12.0 — 2026-11-20

- Codex conserve par défaut à la racine le travail qu’un sous-agent ferait
  avec le même modèle à un effort supérieur. Les exceptions reposent sur un
  besoin précis de qualité ou de délai, ou sur un gain de coût complet mesuré.
- Le triage distingue les lots spécifiés adaptés à Luna des lots qui demandent
  un builder Sol. Avant d’ajouter un deuxième builder Sol, il faut réévaluer
  le coût complet ou établir un besoin précis de qualité ou de délai.
- Les installateurs reconnaissent les consignes Codex d’origine de la 0.11.0
  pour les mettre à jour avec sauvegarde, en préservant les personnalisations.

## 0.11.0 — 2026-11-17 (préparée localement)

- Codex utilise désormais GPT-6.2 Sol pour `builder`, `strategist`,
  `researcher_complex` et `scout_complex`, et GPT-6.2 Astra pour `architect`.
  Les efforts restent respectivement `high`, `medium`, `xhigh`, `xhigh` et `low`.
- Les installateurs migrent les fichiers d’origine de la 0.10.2 avec sauvegarde
  et conservent les personnalisations. L’accès aux modèles suit le déploiement
  Codex annoncé par OpenAI. Les tarifs API sont documentés dans les deux README.

## 0.10.2 — 2026-11-09

- Installation depuis GitHub et migration depuis CodexSkills et ClaudeSkills.
- Nom d’affichage du catalogue Codex aligné sur QuotaOrchestrator.

## 0.10.1 — 2026-11-09 (préparée, commitée et poussée, non publiée)

- Mise à jour de la route dynamique Fable vers Fable 5.2, avec le prérequis
  Claude Code 2.1.321, les restrictions de disponibilité et de conservation
  des données.
- Tarifs standards Fable 5.2 documentés et ajoutés à l'estimateur ; les tarifs
  historiques de Fable 5.1 restent en place.
- Mode Fast et limites de l'estimation JSONL explicités ; contrôles de cohérence
  adaptés à la version et aux tarifs du modèle.

## 0.10.0 — 2026-11-06 (préparée localement, non publiée)

- Les deux catalogues distribuent le même paquet pour Codex et Claude Code.
  Les identifiants d’installation et les préfixes existants restent disponibles.
- Import des cinq rôles Claude Code, de sa skill, de ses deux hooks, de
  l’installateur par projet et des outils de mesure avec leurs tests.
- Séparation des chemins de découverte Codex et Claude Code ; même version
  dans les deux manifestes et guides d’installation et de migration à jour.
- Licence MIT (`LICENSE` à la racine et dans le paquet, champ `license` des deux
  manifestes) et icône du paquet Claude Code (`.claude-plugin/icon.png`).

## 0.9.1 — 2026-11-06 (préparée localement, non publiée)

- Ajout d’un démarrage rapide dans les README anglais et français, avec des liens
  directs vers les options d’installation et les consignes d’utilisation.

## 0.9.0 — 2026-10-26 (préparée localement, non publiée)

- Ajout de GPT-6.1 Terra avec `visual_operator` pour les missions visuelles et
  parcours d'interface bornés, et `writer` pour la rédaction et la synthèse
  de faits établis.
- Raisonnement `medium` par défaut, sélection d'efforts supérieurs selon la
  difficulté et leur application effective par le runtime. Sources officielles,
  tarifs datés et limites documentés ; aucun gain économique projet démontré.
- Routage et copies distribuées actualisés ; migration depuis `0.8.5` avec
  sauvegardes, conservation des personnalisations et tests de régression.
- Guide de maintenance, règle obligatoire de version dans les consignes du
  dépôt et contrôles de cohérence de distribution.
- La proposition intermédiaire `0.8.6`, non publiée, est regroupée dans cette
  évolution mineure. Publication et chargement des profils dans une nouvelle
  conversation restent distincts de la préparation locale.
