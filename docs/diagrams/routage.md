# Décider de déléguer et choisir un rôle

L’agent principal, appelé racine, traite directement une tâche locale et bornée. Pour un lot substantiel, il évalue le coût complet de la délégation, y compris le cadrage, la coordination et l’intégration, ou identifie un besoin précis de capacité, de qualité ou de délai. Un couple modèle–effort identique à celui de la racine exclut la délégation. La racine conserve les décisions et vérifie les preuves ciblées avant d’intégrer le résultat.

```mermaid
flowchart TD
    Demande["Demande utilisateur"] --> Locale{"Tâche locale et bornée ?"}
    Locale -->|Oui| Racine["Traiter à la racine"]
    Locale -->|Non| Justifiee{"Lot autonome et délégation justifiée ?"}
    Justifiee -->|Non| Racine
    Justifiee -->|Oui| Role["Choisir le rôle et le couple modèle–effort"]
    Role --> Exception{"Choix hors profil standard ?"}
    Exception -->|Oui| Skill["Consulter le skill quota-orchestrator"]
    Exception -->|Non| Identique{"Même modèle et même effort que la racine ?"}
    Skill --> Identique
    Identique -->|Oui| Racine
    Identique -->|Non| Mission["Confier un périmètre exclusif avec une preuve d’arrêt"]
    Mission --> Verification["Vérifier les preuves et intégrer le résultat"]
    Racine --> Retour["Répondre à l’utilisateur"]
    Verification --> Retour
```

| Travail à confier | Rôle |
|---|---|
| Suivre un flux dans le code ou les logs en lecture seule | `scout` |
| Répondre à plusieurs questions documentaires ou croiser plusieurs sources | `researcher` |
| Exécuter une validation longue et autonome | `runner` |
| Implémenter un lot au contrat fixé et facile à tester | `builder_luna` sur Codex, `builder-flash` sur Antigravity, `builder` sur Claude Code |
| Concevoir ou intégrer une modification qui demande des arbitrages | `builder` |
| Décomposer un problème complexe ou trancher sur un contexte déjà rassemblé | `strategist` pour le cadrage, `architect` pour l’arbitrage |
| Inspecter une interface ou rédiger à partir de faits établis | `visual_operator` ou `writer` sur Codex, sous-agent `browser` pour l’interface sur Antigravity |

Sur Codex, les variantes `scout_complex` et `researcher_complex` sont réservées aux missions qui exigent une capacité supérieure établie. À modèle identique, augmenter seulement l’effort laisse par défaut le travail à la racine. Pour justifier économiquement la délégation d’une tâche locale, il faut au moins cinq paires d’exécutions complètes, comparables et randomisées en cache froid. Les mesures en cache chaud sont présentées séparément.

**Sources** · `AGENTS.md`, `README.fr.md`
