# Comprendre les intégrations natives

Codex synchronise les profils globaux depuis le paquet installé au démarrage et contrôle le modèle et l’effort avant la création d’un agent. Claude Code charge ses agents depuis le plugin, injecte les règles en début de session et observe l’identité de l’agent après l’appel. Antigravity charge ses règles et ses agents natifs, vérifie si une version plus récente existe et applique des contrôles distincts selon l’outil de délégation.

```mermaid
flowchart TD
    Plugin["QuotaOrchestrator installé"] --> Codex["Codex · 9 profils standard, 2 facultatifs"]
    Plugin --> Claude["Claude Code · 5 agents"]
    Plugin --> Agy["Antigravity · 7 sous-agents"]
    Codex -->|Démarrage| Reconcile["Réconcilier les profils locaux"]
    Codex -->|Avant spawn_agent ou Agent| CodexGuard["Résoudre et comparer modèle et effort"]
    Claude -->|Démarrage, reprise, nettoyage ou compactage| Rules["Injecter les règles CLAUDE.md"]
    Claude -->|Après Agent, Task ou TaskOutput| Identity["Observer l’identité de l’agent"]
    Agy -->|Démarrage| Updates["Vérifier la version disponible"]
    Agy -->|Avant invoke_subagent| Tier["Contrôler le choix du palier ou l’héritage"]
    Agy -->|Avant swarm add| Swarm["Contrôler le modèle explicite et le comparer à la racine"]
```

- **Codex.** La réconciliation s’effectue hors ligne. Les fichiers personnalisés sont préservés et les mises à niveau reconnues sont sauvegardées. Après un changement de profils, ouvrir une nouvelle tâche pour les charger. Le garde-fou refuse une délégation si le couple est identique ou si ses paramètres ne peuvent pas être établis.
- **Claude Code.** Le contrôle d’identité intervient après l’appel. Il sert à observer l’identité à partir des informations disponibles dans la session.
- **Antigravity.** Avec `invoke_subagent`, le garde-fou accepte un palier explicite (`flash_lite`, `flash`, `pro`) ou celui défini dans le profil. Il bloque l’héritage du modèle racine si aucun palier distinct ne peut être établi, sauf pour certains agents natifs à capacité dédiée. Pour `swarm add`, il exige un modèle explicite et refuse une correspondance avec le modèle racine lorsque celui-ci est connu. La vérification au démarrage signale une mise à jour disponible.

**Sources** · `README.fr.md`, `plugins/quota-orchestrator/hooks/codex-hooks.json`, `plugins/quota-orchestrator/hooks/reconcile.py`, `plugins/quota-orchestrator/hooks/check_delegation.py`, `plugins/quota-orchestrator/.claude-plugin/plugin.json`, `hooks.json`, `scripts/check_delegation.py`, `scripts/check_updates.py`
