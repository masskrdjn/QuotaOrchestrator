# Confier une mission à un CLI externe

La délégation externe est activée par défaut dans les consignes de routage de Codex, Claude Code et Antigravity pour les CLI installés (`codex`, `claude`, `grok`, `agy`), sauf restriction explicite de l'utilisateur ou contrainte de confidentialité/ZDR. Le script reçoit une mission autonome en UTF-8, applique le filtrage de politique (`--allow-provider` / `--exclude-provider`) et la quarantaine locale (`~/.quota-orchestrator/cli-health.json`) à chaque cible, puis essaie les replis (`--fallback` / `--auto-fallback`) dans l'ordre. Un dépassement du délai arrête la chaîne.

Dans [Mistral Vibe](../../README.fr.md#mistral-vibe), lancez explicitement
`/quota-orchestrator:route`. Le skill découvre les mêmes cibles avec
`--candidates vibe` et se limite aux missions en lecture. Vibe ne figure
dans aucune liste de cibles ni de replis.

```mermaid
flowchart TD
    Mission["Mission UTF-8 et cible principale"] --> Cible["Prendre la prochaine cible candidate"]
    Cible --> Politique{"Fournisseur autorisé et hors quarantaine ?"}
    Politique -->|Non| Repli{"Reste-t-il une cible à essayer ?"}
    Politique -->|Oui| Disponible{"CLI présent et contrôle du modèle réussi si demandé ?"}
    Disponible -->|Oui| Lancer["Exécuter avec les permissions du CLI cible"]
    Disponible -->|Échec ou indisponibilité| Repli
    Disponible -->|Délai du contrôle dépassé| Erreur["JSON avec le diagnostic"]
    Lancer --> Statut{"Résultat de la tentative"}
    Statut -->|Succès| Resultat["Lever la quarantaine et retourner la réponse JSON"]
    Statut -->|Échec distant classifié| Quarantaine["Enregistrer la quarantaine (fournisseur ou modèle)"] --> Repli
    Statut -->|Autre échec| Repli
    Statut -->|Délai dépassé| Erreur
    Repli -->|Oui| Cible
    Repli -->|Non| Erreur
```

- **Mode.** `read` est le mode par défaut (lecture seule pour Codex, mode plan pour les autres CLI). `write` active l'édition bornée à l'espace de travail sans jamais contourner les garde-fous ; après un échec d'un CLI effectivement lancé en `write`, la chaîne s'arrête (`workspace_uncertain: true`) pour préserver l'état du dépôt avant toute reprise.
- **Périmètre et quarantaine.** `--allow-provider` et `--exclude-provider` filtrent chaque cible (principale, `--fallback` et `--auto-fallback`, ce dernier exigeant au moins un `--allow-provider`). Les erreurs distantes de quota, d'authentification, de forfait ou de modèle placent la cible en quarantaine temporaire dans `~/.quota-orchestrator/cli-health.json` (inspectable via `--health`, réinitialisable via `--reset-health`, contournable ponctuellement via `--ignore-cooldown`). Les erreurs locales OS ne déclenchent jamais de quarantaine.
- **Retour.** Exploiter `response` lorsque `status` vaut `ok`. Si un repli aboutit, `requested` et `attempts` retracent la demande initiale, les cibles exclues ou en quarantaine et les tentatives précédentes. Le compte rendu indique toujours la cible réellement exécutée.

**Sources** · `README.fr.md`, `plugins/quota-orchestrator/codex-skills/external-delegation/SKILL.md`, `vibe/skills/route/SKILL.md`, `plugins/quota-orchestrator/scripts/delegate_external.py`
