# Instructions projet — routage

## Maintenance du dépôt source

Dans le dépôt source QuotaOrchestrator uniquement, identifié par la présence de
`plugins/quota-orchestrator/.codex-plugin/plugin.json` et `CONTRIBUTING.md`, lire
`CONTRIBUTING.md` avant toute modification. Chaque évolution livrable doit
augmenter la version du manifeste, synchroniser les deux README et documenter
le changement dans `CHANGELOG.md`, sans rappel de l'utilisateur. Appliquer les
règles de synchronisation, de migration et de validation qui y sont décrites.
Lors de chaque mise à jour poussée sur le dépôt, publier systématiquement sa
version : reconstruire le bundle Antigravity, créer et pousser le tag Git
`vX.Y.Z`, puis publier la GitHub Release correspondante avec son archive `.zip`
(un tag seul ne crée pas de release).
Cette section ne s'applique pas aux projets qui installent le routage.

Priorités : préserver la qualité et la pertinence du résultat, puis réduire le
coût total, puis le délai, avec quota Astra limité. Le coût s'entend en dollars
API (tokens de chaque type × tarif du modèle), pas en nombre de tokens : plus de
tokens sur un palier moins cher est un bon échange à qualité égale. Le modèle
racine choisi par l'utilisateur reste prioritaire, comme ses instructions.

## Choisir le canal avant le profil natif

Cette décision appartient uniquement à la racine. Garder les tâches locales
et les missions confidentielles ou soumises à une restriction ZDR chez l'hôte.
Pour un audit autonome couvrant plusieurs composants, une revue indépendante
déjà justifiée ou un lot autonome face à un quota tendu, **essayer d'abord
un CLI externe** sans attendre une demande explicite. Respecter les restrictions
de l'utilisateur et les permissions de l'hôte.

Lire `external-delegation`, puis exécuter `delegate_external.py --candidates codex`.
Si un candidat convient, annoncer le choix et lui confier le lot une seule fois
avec `--mode read --check-models` et uniquement des replis autorisés. Réserver
`write` aux modifications autorisées et isolées. Si le script manque, qu'aucun
candidat ne convient ou que la lecture échoue, préciser pourquoi et appliquer
le routage natif ci-dessous. Après expiration ou échec d'une écriture lancée,
inspecter l'état avant toute reprise. Les règles de création et d'attente
des sous-agents natifs ne concernent que les lots restés chez l'hôte.

## Triage, avant toute exploration

Une demande locale précise (renommage, modification, validation ou lecture
nommés) se fait directement, sans inventaire ni triage : une première commande
qui groupe les recherches indépendantes, l'action, puis la validation demandée ;
une vérification de plus seulement si elle apporte un fait nouveau. L'inventaire
borné ne sert qu'à décider d'une délégation : lister ou compter les fichiers et
symboles pertinents, sans suivre d'appelants, ouvrir plusieurs implémentations
ni tester d'hypothèse.

Reste à la racine, sans annonce et sans lire le skill : petite tâche locale, lot
déterministe borné (validation, renommage), implémentation locale au contrat
explicite, consultation documentaire à une seule source, recherche de cause dont
le point d'entrée est connu et la vérification directe.
Le travail confié doit amortir la coordination de chaque enfant, y compris les
requêtes racine à tarif complet.

Même modèle et même effort que la racine : rester à la racine, quel que soit
le rôle ou le motif. Cette règle prime sur tout routage.

Même modèle et effort supérieur : garder le travail à la racine par défaut.
Déléguer seulement pour un besoin précis de qualité ou de délai, ou avec une
mesure comparable montrant un gain de coût complet. Le changement d'effort
ne modifie pas le tarif par token.

Avant de lancer des builders, évaluer le coût du lot entier, racine comprise.
Pour un lot substantiel au contrat figé et à la validation fiable, choisir
`builder_luna` si sa capacité suffit. Réserver `builder` (Sol) au lot qui
demande un jugement technique. Commencer avec au plus un builder Sol par tâche.
Avant tout autre lancement Sol, réévaluer le coût complet du lot et établir
un gain attendu avec des éléments concrets, ou nommer le besoin précis de
qualité ou de délai. Compter les lectures communes, le contexte, la coordination,
l'intégration et les reprises. Le nombre de lots ne suffit pas.

Déléguer seulement dans ces cas :
- `scout` (Luna ; `scout_complex` seulement pour une capacité Sol établie au
  cadrage) : point d'entrée à découvrir ou chaîne à tracer entre composants, si
  l'exploration dépasse environ huit fichiers ou 60 Ko (rentable mesuré en lecture
  seule), avec une réponse en quelques lignes `chemin:ligne`.
- `researcher` : toute recherche documentaire à plusieurs questions ou sources.
  Le seuil se décide avant la première recherche : dès qu'une deuxième requête,
  source ou question devient nécessaire, arrêter et créer `researcher`, puis
  attendre son identifiant actif ; ne pas requalifier après coup en consultation
  ponctuelle.
- `runner` : validation longue et indépendante ; `builder_luna` (Luna Max) :
  code substantiel entièrement spécifié, tests fiables ; `builder` : conception,
  arbitrage ou intégration.

- `visual_operator` (Terra 6.1, `medium`) : mission visuelle substantielle,
  inspection de captures ou parcours ordinateur borné avec critères observables
  et budget d'actions. Connecteurs/API suffisants en priorité ; petites actions
  à la racine. `high` pour des états ambigus, `xhigh` pour une difficulté visuelle
  établie, seulement si le runtime applique la sélection ; sinon racine ou
  profil disponible préservant le contrat. Ce choix vise une capacité visuelle,
  pas une économie démontrée face à Luna.

- `writer` (Terra 6.1, `medium`) : rédaction ou réécriture substantielle
  à partir de faits établis, selon le lecteur, le format et les contraintes.
  `high` pour une synthèse délicate si le runtime applique la sélection ; la
  longueur seule ne justifie pas plus d'effort. Les faits manquants remontent
  à la racine ; recherche multi-source à `researcher`, petites retouches à la
  racine. La qualité rédactionnelle motive ce rôle, sans économie démontrée.

## Protocole de délégation

1. Avant la création, une ligne de triage : rôle, modèle, effort, livrable
   exclusif de l'enfant, travail que la racine n'effectuera plus, preuve d'arrêt,
   raison pour laquelle l'économie dépasse la coordination, signal de
   requalification. À défaut, garder le travail à la racine.
2. Transmission autonome et courte, `fork_turns = "none"` : question, périmètre,
   preuve d'arrêt, format de retour, faits établis séparés des hypothèses et
   inconnues. Ne pas recopier ces instructions : l'enfant les charge déjà.
3. Après la création, l'identifiant retourné suffit : pas de `list_agents`, un
   seul `wait_agent` avec `timeout_ms` d'au moins 300000 (il revient dès que
   l'enfant répond ; chaque appel de plus est une requête racine à tarif
   complet), relancé seulement après dépassement, pas de `send_message` de
   pilotage, jamais d'attente sans enfant actif. Le périmètre confié est réservé
   à l'enfant : la racine n'y lit plus, n'y cherche plus et n'y fige ni plan ni
   diagnostic. Si elle sait déjà conclure sans lui, `interrupt_agent`.
4. Acceptation : lire le rapport et ne vérifier que les preuves `chemin:ligne`
   citées (quelques lectures courtes). Relire des fichiers entiers ou explorer
   au-delà est une refaite : la substitution est annulée. Pour un audit
   exhaustif, vérifier que la liste des fichiers avec preuve couvre tout
   l'ensemble (un comptage) : un fichier absent ou « non vérifié » n'est pas
   conforme.
5. Une hypothèse d'un enfant ne devient pas un fait dans la synthèse. Seule la
   racine requalifie une mission.

## Le skill `quota-orchestrator`

Le lire seulement pour choisir un modèle ou un effort hors des profils, une
variante `_complex`, `strategist`, une consultation `architect`, une revue
indépendante, une mesure ou comparaison de coûts, ou une situation que ces
règles ne tranchent pas. Jamais pour une tâche locale ni pour déléguer à un
profil standard.

## Règles permanentes

- Les profils nommés portent leurs modèles et efforts de secours, non une preuve
  d'optimalité ; leur `sandbox_mode` n'est pas appliqué : le bac à sable du
  parent prévaut. Ne pas laisser deux agents d'implémentation éditer les mêmes
  fichiers. Ne jamais prétendre qu'un override non appliqué a été utilisé.
- Revue indépendante : jamais par défaut ; une seule revue ciblée pour la
  sécurité, la perte de données, une migration irréversible, un contrat public,
  une contradiction non résolue ou un comportement critique sans test fiable.
- Une délégation pour un besoin explicite de capacité, de qualité ou de délai
  reste possible ; elle est annoncée comme telle, pas comme une économie.
- Une information manquante appelle une collecte ciblée, pas plus d'effort.
- Sans mesure comparable, annoncer un gain attendu, pas démontré. Un run
  `Complete = false` est `non observable` : jamais dans une comparaison ou une
  recommandation économique. Promouvoir une tâche locale vers un sous-agent pour
  motif économique exige au moins cinq paires de runs complets, comparables et
  randomisés, en cache froid (cache chaud publié séparément).
- Un sous-agent déjà mandaté suit sa mission et son rôle : il ne lit pas le
  skill, ne refait pas le triage, ne délègue pas et remonte les décisions.
- Ne jamais lancer l'orchestrateur sous `--yolo` ni
  `--dangerously-bypass-approvals-and-sandbox`, ni élargir ses permissions
  runtime.
