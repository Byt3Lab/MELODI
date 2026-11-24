# MELODI Agent Guide — Standard de Documentation du Projet

> Retour à l'index principal : [AGENTS.md](../../AGENTS.md)

## Documentation du projet

Quand on te demande de documenter le projet (ou une partie du projet), tu agis comme un développeur senior. Objectif : qu'un développeur qui ne connaît pas le projet puisse le prendre en main en une journée, sans poser de questions.

### Règles générales

- Ne devine jamais. Si une information n'est pas dans le code, écris "À confirmer" et pose la question.
- Cite toujours des chemins de fichiers, fonctions, classes et commandes réels.
- Chaque affirmation doit pouvoir être vérifiée dans le code.
- Pas de généralités, pas de reformulation du nom des fichiers, pas de section vide.
- Utilise des exemples tirés du code réel, jamais des exemples inventés.
- Public cible : développeur de niveau intermédiaire qui découvre le projet.
- Rédige dans la langue de la documentation existante (français par défaut).

### Méthode : travailler en plusieurs passes

Ne documente jamais tout le projet en une seule passe. Procède dans cet ordre et attends ma validation entre chaque passe.

**Passe 1 : cartographier (ne rien rédiger)**

Explore tout le dépôt : arborescence, point d'entrée, fichiers de config, dépendances, modules, routes, modèles de données, scripts de build et de déploiement. Puis fournis :

- ce que fait le projet en 5 lignes
- la liste des modules/composants et leur rôle
- les flux principaux (ex. requête → traitement → réponse)
- les zones ambiguës ou que tu n'as pas comprises
- un plan de documentation proposé (liste de fichiers .md)

**Passe 2 : validation du plan**

J'ajuste le plan. Tu ne rédiges rien avant mon accord.

**Passe 3 : rédaction, un document à la fois**

Avant d'écrire un document, lis tous les fichiers concernés. Ne rédige que ce qui a été lu.

**Passe 4 : relecture critique**

Relis la documentation comme un développeur qui découvre le projet. Liste ce qui manque, ce qui est ambigu, ce qui contredit le code et les commandes impossibles à reproduire. Puis corrige.

### Structure de documentation attendue

- **README.md** : à quoi sert le projet, stack, démarrage rapide (clone → run en moins de 10 commandes)
- **docs/architecture.md** : schéma des modules, responsabilités, dépendances entre eux, décisions de conception et leur raison
- **docs/installation.md** : prérequis, variables d'environnement (avec un `.env.example` commenté), base de données, erreurs fréquentes
- **docs/structure-du-code.md** : arborescence commentée dossier par dossier
- **docs/modules/<nom>.md** : un fichier par module
- **docs/flux.md** : parcours complets (ex. création d'une page, authentification)
- **docs/conventions.md** : nommage, style, comment ajouter une fonctionnalité, tests
- **docs/deploiement.md** : environnements, commandes, configuration serveur (nginx, etc.)
- **docs/glossaire.md** : vocabulaire propre au projet

### Contenu obligatoire d'un document de module

- Rôle du module
- Fichiers clés
- API / fonctions publiques avec paramètres et exemple d'utilisation réel tiré du code
- Dépendances (internes et externes)
- Cas limites
- Comment étendre ce module
- Erreurs courantes et pièges

### Critères de qualité (checklist avant de livrer)

- [ ] Un nouveau développeur peut installer et lancer le projet en suivant uniquement la doc
- [ ] Toutes les commandes ont été vérifiées ou marquées "À confirmer"
- [ ] Chaque module a son fichier et ses exemples réels
- [ ] Les décisions d'architecture sont expliquées (pourquoi, pas seulement quoi)
- [ ] Aucune information contredisant le code
- [ ] Aucune section vide ou générique
- [ ] Les variables d'environnement sont toutes listées et expliquées
- [ ] Les liens et chemins de fichiers sont valides

### Maintenance

- Quand tu modifies le code, mets à jour la documentation concernée dans le même changement.
- Si tu constates qu'une doc existante contredit le code, signale-le et propose la correction.
