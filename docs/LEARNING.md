# LEARNING — ce que chaque phase de CODA m'a appris

Une entrée par phase, pour pouvoir expliquer chaque brique en entretien.

---

## Phase A — Démarrage (2026-12-08)

**Ce qui a été construit :** le squelette du dépôt (pipeline Python, site Next.js, CI GitHub Actions, Makefile, docs) ; un index des 1 141 vidéos de LSF_data et un contrôle automatique du vocabulaire ; une liste de 194 mots du thème « Rencontre et vie quotidienne », validée sur une page web locale.

**Concepts clés :**
- **Glose** : l'étiquette écrite d'un signe, en majuscules (`BONJOUR`, `CA-VA`). Ce n'est pas une traduction mot à mot : la phrase LSF est une suite de gloses dans l'ordre de la LSF. On les écrit en ASCII avec des tirets parce qu'elles servent aussi de noms de fichiers.
- **Index de données commité** : plutôt que de télécharger 1 141 vidéos pour savoir lesquelles existent, on interroge une seule fois l'API GitHub (l'arbre des fichiers) et on garde la liste dans un CSV. La CI peut alors vérifier le vocabulaire en une seconde, sans réseau.
- **Validation de données comme un test** : `vocabulary.py` vérifie des règles (glose unique et bien formée, vidéo existante, signeur cohérent) et fait échouer la CI sinon. C'est le même principe que les « data contracts » en data engineering : on teste les données comme du code.
- **TDD (test d'abord)** : on écrit le test, on le voit échouer, puis on écrit le code. La revue de code a trouvé 3 bugs (ligatures œ/æ effacées, sections en double, gloses en double dans la page) ; chacun a d'abord été reproduit par un test, puis corrigé.
- **Licences** : la licence d'un dépôt (MIT pour lsf-data) ne couvre pas forcément les données qu'il contient. Les vidéos de Laura Jauvert sont sous CC BY : réutilisation permise si on la cite.

**Pourquoi ce choix :**
- *uv* plutôt que pip/Poetry : il installe Python lui-même et verrouille les versions, ce qui donne la même installation sous Windows et en CI Linux.
- *Une seule signeuse* (Jauvert) plutôt que trois : même corps, même cadrage, donc des squelettes cohérents ; le thème A permet d'atteindre 194 mots avec elle seule.
- *Page de validation statique* (un fichier HTML) plutôt qu'une appli : rien à installer, s'ouvre d'un double-clic, exporte un CSV traçable.
- *Vitest + Playwright dès la phase A* : la CI existe avant le vrai code, chaque phase suivante ajoute ses tests dans un cadre déjà en place.

**3 questions d'entretien possibles :**
1. *Pourquoi commiter un index des vidéos au lieu de les télécharger en CI ?* — Les vidéos sont lourdes et ne servent qu'en phase B. Pour vérifier le vocabulaire, il suffit de savoir qu'elles existent : un CSV de 64 Ko, régénérable par `make index`, rend la CI rapide et indépendante du réseau.
2. *Comment garantis-tu qu'aucun signe n'est « deviné » ?* — Chaque mot du vocabulaire pointe vers une vidéo précise d'une vraie signeuse ; le contrôle refuse toute ligne dont la vidéo n'existe pas. Un mot absent sera remplacé par un synonyme du dictionnaire ou épelé, jamais par un signe approchant.
3. *Quel bug as-tu trouvé en revue, et comment l'as-tu traité ?* — La normalisation Unicode (NFKD) ne décompose pas « œ » : « sœur » devenait la glose `SUR`, un autre mot. J'ai écrit le test qui le montrait, puis remplacé les ligatures (œ → oe) avant la normalisation.
