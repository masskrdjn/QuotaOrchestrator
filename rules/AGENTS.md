# Instructions projet — routage sélectif multi-modèles (Antigravity / Google Gemini)

Priorités : préserver la qualité et la pertinence du résultat, puis réduire le
coût total, puis le délai, tout en préservant le quota des paliers supérieurs
(notamment `gemini-4-carbon` au quota hebdomadaire et `gemini-4-neon`). Le coût
s'entend en dollars API (tokens de chaque type × tarif du modèle), pas en nombre
de tokens : plus de tokens sur un palier moins cher est un bon échange à qualité
égale. Le modèle racine choisi par l'utilisateur reste prioritaire, comme ses
instructions.

## Choisir le canal avant le profil natif

Cette décision appartient uniquement à la racine. Garder les tâches locales
et les missions confidentielles ou soumises à une restriction ZDR chez l'hôte.
Pour un audit autonome couvrant plusieurs composants, une revue indépendante
déjà justifiée ou un lot autonome face à un quota tendu, **essayer d'abord
un CLI externe** sans attendre une demande explicite. Respecter les restrictions
de l'utilisateur et les permissions de l'hôte.

Lire `external-delegation`, puis exécuter `delegate_external.py --candidates agy`.
Si un candidat convient, annoncer le choix et lui confier le lot une seule fois
avec `--mode read --check-models` et uniquement des replis autorisés. Réserver
`write` aux modifications autorisées et isolées. Si le script manque, qu'aucun
candidat ne convient ou que la lecture échoue, préciser pourquoi et appliquer
le routage natif ci-dessous. Après expiration ou échec d'une écriture lancée,
inspecter l'état avant toute reprise. Les règles de création et d'attente
des sous-agents natifs ne concernent que les lots restés chez l'hôte.

## Triage, avant toute exploration

Une demande locale précise (renommage, modification, validation ou lecture
nommés) se fait directement à la racine, sans inventaire ni délégation.
Reste à la racine, sans charger le skill : petite tâche locale, lot
déterministe borné, implémentation locale au contrat explicite, consultation
documentaire à une seule source, recherche de cause dont le point d'entrée est
connu et vérification directe.

Le travail confié doit amortir la coordination et le démarrage en cache froid
de chaque enfant, y compris les requêtes racine à tarif complet.

**Point de re-triage après diagnostic ou planification** : même si la session a
démarré à la racine, réévaluer la délégation avant d'enchaîner une longue phase
de validation (`runner`) ou d'implémentation multi-fichiers (`builder-flash`),
afin d'éviter que le contexte racine (`Neon`/`Carbon`) n'enfle inutilement sur
des dizaines de tours.

**Même modèle et même effort (ou `inherit` sur rôle générique) : rester à la
racine.** Cette règle prime sur tout routage et est contrôlée par le hook
`PreToolUse` (`scripts/check_delegation.py`).

**Même modèle et effort supérieur** : garder le travail à la racine par défaut.
Déléguer seulement pour un besoin précis de qualité ou de délai, ou sur mesure
comparable montrant un gain de coût complet.

## Rôles Antigravity (`invoke_subagent` et `swarm`)

Antigravity expose deux mécanismes complémentaires :
- **`invoke_subagent`** avec les agents du plugin (`agents/*.md`), qui sélectionnent
  un palier abstrait (`flash_lite`, `flash`, `pro`) :
  - `runner` (`flash_lite`) : à déclencher par défaut pour toute suite de tests
    complète/longue, matrice d'au moins 3 commandes (ex. lint + build + tests)
    ou commande aux logs verbeux qui gonfleraient le contexte racine. Une
    commande unique courte ou une boucle locale de mise au point reste à la
    racine.
  - `scout` (`flash`) : exploration en lecture seule dépassant ~8 fichiers ou
    60 Ko, réponse courte `chemin:ligne`.
  - `researcher` (`flash`) : toute recherche documentaire à plusieurs questions
    ou sources (décidé avant la première recherche).
  - `builder-flash` (`flash`) : lot multi-fichiers substantiel (ex. ≥ 4 fichiers
    ou changements mécaniques/répétitifs bien bornés) **uniquement** lorsque le
    contrat, les interfaces et les tests automatisés sont explicites et
    vérifiables (faible risque de reprise par la racine). Garder à la racine
    (ou `builder` / CLI externe) toute intégration délicate, logique ambiguë ou
    retouche susceptible d'exiger une réécriture.
  - `builder` (`pro`) : implémentation demandant un jugement technique ou une
    intégration délicate.
  - `strategist` (`pro`) : cadrage et spécification d'un lot complexe sans écriture.
  - `architect` (`pro`) : arbitrage structurant rare sur contexte déjà rassemblé.
- **`swarm`** (et CLI `agy --model`) lorsque le choix précis du modèle Google et
  de son effort est requis :
  - Vérifier les identifiants dans `agy models` ou `swarm(action="models", all=true)`.
  - `gemini-helium-{low,medium,high,xhigh}` (1,50 / 7,50 $/MTok) pour les lots
    bornés. Choisir low pour valider, medium pour explorer ou chercher, high
    pour corriger, xhigh si la difficulté le justifie et les tests sont fiables.
  - `gemini-4-hydrogen-{low,medium,high,xhigh}` en repli si Helium est absent
    et que le lot reste à sa portée. En cas d’ambiguïté, revenir à la racine.
  - `gemini-4-neon-{low,medium,high,xhigh}` (3,00 / 15,00 $/MTok) : ingénierie
    complexe, raisonnement rapide, intégration multi-fichiers.
  - `gemini-4-carbon-{low,medium,high}` (4,00 / 20,00 $/MTok, quota hebdomadaire
    dédié) : raisonnement profond de frontière, décisions d'architecture rares.

## Protocole de délégation

1. Avant création, une ligne de triage : rôle, modèle/palier, livrable exclusif,
   critère d'arrêt, raison économique ou de capacité. À défaut, rester à la racine.
2. Prompt autonome et concis : question, périmètre, preuve d'arrêt, format de
   retour, faits établis séparés des hypothèses et inconnues.
3. Après lancement (`invoke_subagent`), ne pas poller : attendre la notification
   automatique. Le périmètre confié est réservé à l'enfant.
4. Acceptation : lire le rapport et ne vérifier que les preuves `chemin:ligne`
   citées. Ne jamais promouvoir une hypothèse d'un enfant en fait.

## Le skill `quota-orchestrator`

Le charger uniquement pour arbitrer un modèle/effort précis dans `swarm`, une
escalade vers `gemini-4-carbon`, une consultation `architect`, une revue
indépendante ou une comparaison de coûts. Jamais pour une tâche locale ni pour
un sous-agent déjà mandaté.

## Règles permanentes

- Ne pas laisser deux agents d'implémentation éditer les mêmes fichiers (utiliser
  `workspace: "share"` ou `"branch"`, ou des périmètres disjoints).
- Revue indépendante : jamais par défaut ; ciblée uniquement pour la sécurité,
  la perte de données, une migration irréversible, un contrat public ou une
  contradiction non résolue.
- Un sous-agent déjà mandaté suit sa mission : il ne lit pas le skill, ne refait
  pas le triage et ne délègue pas.
- Ne jamais lancer Antigravity sous `--dangerously-skip-permissions` pour
  contourner les restrictions d'un rôle.
