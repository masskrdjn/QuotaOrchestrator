# QuotaOrchestrator pour Antigravity (Google Gemini)

[English](README.md) · [Vue d'ensemble du dépôt](../README.fr.md) · [Guide Codex](../plugins/quota-orchestrator/codex/README.fr.md) · [Guide Claude Code](../plugins/quota-orchestrator/claude/README.fr.md)

Routage sélectif multi-modèles pour les modèles **Google Gemini** dans **Google Antigravity** (App, CLI et IDE). Confie les lots substantiels et bornés à des sous-agents spécialisés et à des paliers Gemini moins coûteux, tout en conservant décisions, intégration et petites tâches locales à la racine.

> [!IMPORTANT]
> Version actuelle du plugin : **0.22.0**.

## Prérequis

- **Google Antigravity** (CLI `agy`, App ou IDE).
- **Python 3.11+** disponible dans le `PATH` sous la commande `python` (requis par le hook garde-fou `PreToolUse`).

## Installation

### Depuis GitHub

```bash
agy plugin install https://github.com/masskrdjn/QuotaOrchestrator
```

### Depuis un clone local

```bash
agy plugin validate .
agy plugin install .
agy plugin list
```

> **Note (dépôt multi-outils)** : `agy plugin validate .` signale un avertissement attendu sur le fichier racine `AGENTS.md` (destiné à Codex et aux contributeurs ; Antigravity charge `rules/AGENTS.md`). L'archive `.zip` de release passe `agy plugin validate --strict` sans aucun avertissement.

### Empaquetage et catalogue Marketplace

Le validateur `agy plugin validate ./.antigravity-plugin/marketplace.json` exige une URL `https://` pointant vers une archive `.zip` accompagnée de son empreinte `sha256`. Depuis la racine du dépôt, construisez et contrôlez le bundle déterministe avant de publier une release GitHub :

```bash
python scripts/build_antigravity_bundle.py
python scripts/build_antigravity_bundle.py --check
agy plugin validate --strict ./dist/quota-orchestrator-antigravity-0.22.0.zip
```

Joignez le fichier `dist/quota-orchestrator-antigravity-<version>.zip` à la release GitHub correspondante (`v<version>`), puis vérifiez le catalogue distant avec `agy plugin validate --strict ./.antigravity-plugin/marketplace.json`.

## Composants inclus

- **7 sous-agents natifs** (`agents/*.md`) pour `invoke_subagent` :
  - `runner` (`flash_lite`) — barrières de validation longues et matrices de tests indépendantes.
  - `scout` (`flash`) — exploration en lecture seule avec preuves `chemin:ligne`.
  - `researcher` (`flash`) — recherche documentaire multi-sources.
  - `builder-flash` (`flash`) — implémentation substantielle au contrat figé et testable.
  - `builder` (`pro`) — implémentation complexe demandant un jugement technique.
  - `strategist` (`pro`) — cadrage, découpage et spécification sans écriture.
  - `architect` (`pro`) — décisions d'architecture rares sur enveloppe bornée.
- **Règles de routage actives** (`rules/AGENTS.md`) — seuils de triage, interdiction même modèle/même effort et préservation des quotas.
- **Skill à la demande** (`skills/quota-orchestrator/SKILL.md`) — grille complète des modèles Google Gemini et de leurs efforts pour `swarm` et `agy --model` (`gemini-helium-*`, `gemini-4-hydrogen-*`, `gemini-4-neon-*`, `gemini-4-carbon-*`).
- **Garde-fou `PreToolUse`** (`hooks.json` + `scripts/check_delegation.py`) — refuse les délégations redondantes au même modèle et même effort que la racine (`invoke_subagent` en `inherit` sur rôle générique, ou `swarm` `add` sans modèle ou avec un modèle identique à la racine). Requiert Python 3.11+ disponible en tant que `python`.
- **Preflight temporaire `PreToolUse`** (`hooks.json` + `scripts/env_preflight.py`) — avant une commande de tests, vérifie sans état sur disque le cycle `mkdtemp → write → read → list → unlink → rmdir` dans le dossier temporaire actif et arrête immédiatement avec un diagnostic d'une ligne au lieu de laisser toute la suite échouer sur une erreur de permissions ; désactivable via `QUOTA_ORCHESTRATOR_DISABLE_ENV_PREFLIGHT=1`.
- **Skill de délégation externe** (`skills/external-delegation/SKILL.md` + `scripts/delegate_external.py`) — orchestre des missions inter-CLI vers Codex, Claude Code, Grok Build, Mistral Vibe et Antigravity selon les capacités et niveaux d'effort, avec modes `read`/`write` bornés, vérification des modèles exposés (`--check-models` / `--list-models`) et chaînes de repli `--fallback`.
- **Vérificateur de mises à jour `SessionStart`** (`hooks.json` + `scripts/check_updates.py`) — interroge GitHub au maximum une fois toutes les **2 heures** (cache local, timeout 2 s, silencieux hors-ligne) et affiche un `systemMessage` non bloquant lorsqu'une version plus récente de QuotaOrchestrator est disponible. Ne modifie jamais les fichiers du plugin automatiquement ; désactivable via `QUOTA_ORCHESTRATOR_DISABLE_UPDATE_CHECK=1`.

## Paliers de modèles Google Gemini

| Surface | Palier / Identifiants modèle | Usage typique |
|---|---|---|
| `invoke_subagent` | `flash_lite` | `runner` |
| `invoke_subagent` | `flash` | `scout`, `researcher`, `builder-flash` |
| `invoke_subagent` | `pro` | `builder`, `strategist`, `architect` |
| `swarm` / CLI | `gemini-helium-{low,medium,high,xhigh}` | Validation (low), exploration et recherche (medium), corrections ciblées (high), tâches difficiles bien délimitées (xhigh) |
| `swarm` / CLI | `gemini-4-hydrogen-{low,medium,high,xhigh}` | Repli si Helium est indisponible et le contrat reste vérifiable |
| `swarm` / CLI | `gemini-4-neon-{low,medium,high,xhigh}` | Racine par défaut, ingénierie complexe, intégration (3,00 / 15,00 $/MTok) |
| `swarm` / CLI | `gemini-4-carbon-{low,medium,high}` | Raisonnement frontière rare et consultations `architect` (4,00 / 20,00 $/MTok ; quota hebdomadaire dédié) |

Le 18 décembre 2026, [Google](https://blog.google/innovation-and-ai/models-and-research/gemini-models/introducing-gemini-helium/) annonce pour Helium un contexte de 1 million de tokens et un tarif API de 1,50 $ en entrée et 7,50 $ en sortie par million de tokens. Les gains annoncés sur Hydrogen restent à mesurer ici. Vérifiez le quota séparément et confirmez les identifiants avec `agy models` ou `swarm(action="models", all=true)`. Le catalogue CLI observé ne propose ni l’effort API `minimal` ni Gemini 3.8 Flash. Les paliers natifs restent abstraits.

## Politique de routage et limites de sécurité

- **Petites tâches locales à la racine** : modifications locales, vérifications directes, recherches à source unique et tâches dont le point d'entrée est connu n'amortissent pas la coordination.
- **Aucune délégation redondante** : déléguer au même modèle et même effort que la racine est interdit et bloqué par `scripts/check_delegation.py`.
- **Pas de polling** : après `invoke_subagent`, attendre la notification automatique de réveil.
- **Éditions parallèles isolées** : ne jamais laisser deux agents d'implémentation modifier les mêmes fichiers simultanément ; utiliser des périmètres disjoints ou `workspace: "share"` / `"branch"` dans `swarm`.
- **Rôles en lecture seule** : `architect` et `strategist` n'éditent rien et ne délèguent pas ; les sous-agents mandatés ne chargent pas le skill de routage et ne délèguent pas.
- **Ne pas contourner les permissions** : ne jamais lancer Antigravity sous `--dangerously-skip-permissions`.

## Validation

Depuis la racine du dépôt :

```bash
python -m unittest tests/antigravity_plugin_test.py
agy plugin validate .
python scripts/build_antigravity_bundle.py --check
```
