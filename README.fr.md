## TP DevSecOps – Microservices & Sécurité

*[English version](README.md)*

Ce dépôt contient l'implémentation complète du TP DevSecOps du cours de l'ESME (énoncé non inclus).
Il est prêt à être présenté (architecture, pipeline CI/CD, contrôles de sécurité et démonstration avant/après).

### Structure principale

- `services/api-gateway` : microservice Flask jouant le rôle d'API gateway (`/health`, `/items`).
- `services/catalog` : microservice Flask de catalogue (`/health`, `/items`, `/discount` corrigé).
- `monitoring/` : scripts `smoke.sh` et `supervision.sh` exécutés en CI.
- `compose.staging.yml` : environnement Docker Compose pour le staging.
- `.gitlab-ci.yml` : pipeline GitLab avec tests, scanners sécurité, déploiement et supervision (option GitLab).
- `.github/workflows/ci.yml` : pipeline GitHub Actions équivalente (option GitHub).
- `docs/TP-DevSecOps.md` : document du TP.

### Architecture du code (vue d'ensemble)

```txt
TP_DevSecOps/
├── services/
│   ├── __init__.py
│   ├── api-gateway/
│   │   ├── app.py
│   │   ├── requirements.txt
│   │   └── Dockerfile
│   └── catalog/
│       ├── __init__.py
│       ├── app.py
│       ├── requirements.txt
│       ├── Dockerfile
│       └── tests/
│           └── test_catalog.py
├── monitoring/
│   ├── smoke.sh
│   └── supervision.sh
├── compose.staging.yml
├── .github/
│   └── workflows/
│       └── ci.yml
├── .gitlab-ci.yml
├── docs/
│   └── TP-DevSecOps.md
└── README.md
```

### Lancer le projet en local (staging)

1. Prérequis : Docker + Docker Compose.
2. À la racine du repo :

   ```bash
   docker compose -f compose.staging.yml up -d --build
   ```
3. Vérifications rapides :

   ```bash
   curl http://localhost:5001/health     # catalog
   curl http://localhost:5000/health     # api-gateway
   curl http://localhost:5000/items      # liste d'items
   ```

### Scripts de supervision en local

```bash
BASE_URL=http://localhost:5001 bash monitoring/smoke.sh
BASE_URL=http://localhost:5001 bash monitoring/supervision.sh
```

### Démonstration "vuln-demo" (avant / après)

Pour suivre exactement le scénario du sujet :

1. **Branche vulnérable** :

   - Créer une branche : `git checkout -b vuln-demo` (déjà fait dans ce repo, elle contient le code vulnérable).
   - Pousser : `git push -u origin vuln-demo`.
   - Résultat attendu : **pipeline rouge** (secrets, SAST, vulnérabilités, test `/discount` qui casse).
2. **Branche corrigée (main)** :

   - Sur `main`, garder le code actuel dans `services/catalog/app.py` et les tests dans `services/catalog/tests/test_catalog.py`.
   - Résultat attendu : **pipeline verte** (tous les jobs passent, y compris les scanners et la supervision).

à montrer :

- Le pipeline `.gitlab-ci.yml` et les stages (`test`, `security`, `build`, `deploy`, `supervision`).
- Les jobs de sécurité (Gitleaks, Semgrep, Trivy fs, Trivy image) et leurs gates.
- Le staging lancé automatiquement, puis les logs de `smoke.sh` / `supervision.sh` (artefact `smoke.json`).

### Résumé des 4 parties du TP 
- **Partie 1 – Description du système**

  - Application composée de **deux microservices Flask** : `api-gateway` (point d’entrée HTTP) et `catalog` (catalogue produit simple).
  - Communications **HTTP/REST** : `api-gateway` appelle `catalog` via `CATALOG_BASE_URL`.
  - Tout est **conteneurisé avec Docker**, orchestré par `compose.staging.yml` (un seul `docker compose up` pour lancer le staging).
  - Les points d’entrée exposés (`/health`, `/items`) et les flux de données (client → api-gateway → catalog) sont décrits dans `docs/TP-DevSecOps.md`.
- **Partie 2 – Pipeline CI/CD exécutable**

  - Pipeline définie pour **GitHub Actions** dans `.github/workflows/ci.yml` (et équivalent GitLab possible avec `.gitlab-ci.yml`).
  - Stages/logique :
    - **Tests** : job `unit_tests` (pytest sur `services/catalog/tests`).
    - **Sécurité** : jobs `gitleaks_scan`, `semgrep_sast`, `trivy_fs`, `trivy_image`.
    - **Déploiement** : build des images puis `docker compose -f compose.staging.yml up -d --build`.
    - **Supervision** : exécution de `monitoring/smoke.sh` et `monitoring/supervision.sh` sur le staging.
  - Un **commit sur main** déclenche automatiquement la CI et, si tout est vert, déploie un staging fonctionnel puis exécute smoke + supervision.
- **Partie 3 – Analyse des risques & mapping des contrôles**

  - Au moins **6 risques** identifiés (indisponibilité d’un microservice, régression fonctionnelle, mauvaise config de staging, secrets committés, vulnérabilités deps/images, mauvaises pratiques de code).
  - Pour chaque risque : **impact**, **probabilité**, **contrôle automatisé** (tests, healthchecks, Gitleaks, Trivy, Semgrep) et **gate** qui bloque la pipeline si le contrôle échoue.
  - Les **limites de l’automatisation** sont explicitées (faux positifs, couverture partielle, dépendance aux bases CVE…), et les 3 risques clés à commenter sont : secrets, vulnérabilités deps/images, injections/mauvaises pratiques.

  **Tableau 1 – Mapping risques → contrôles**

  | Risque                                   | Exemple concret                                           | Impact                                      | Probabilité | Contrôle automatisé                              | Gate (seuil)                    |
  | ---------------------------------------- | --------------------------------------------------------- | ------------------------------------------- | ----------- | ------------------------------------------------ | -------------------------------- |
  | Indisponibilité d’un microservice        | `catalog` ne répond plus à `/health`                     | Erreurs 5xx, perte de service               | Moyenne     | Healthchecks Docker + `smoke.sh` + `supervision.sh` | Échec healthcheck/script => KO   |
  | Régression fonctionnelle                 | `/items` ou `/discount` renvoie une erreur               | Comportement inattendu pour les clients     | Moyenne     | Tests `pytest` sur `services/catalog/tests`      | Tests rouges => pipeline KO      |
  | Mauvaise configuration du staging        | Mauvais ports / service non démarré                      | Staging inutilisable                        | Moyenne     | `compose.staging.yml` versionné + `depends_on`   | Échec `docker compose` => KO     |
  | Secret committé                          | `SECRET_KEY` ou token en dur dans le code                | Compromission de comptes / données          | Moyenne     | Scan Gitleaks (`gitleaks_scan`)                  | Findings > 0 => pipeline KO      |
  | Vulnérabilités dans deps / images        | Lib ou image Docker avec CVE HIGH/CRITICAL               | RCE, DoS, fuite de données                  | Moyenne     | Trivy fs (`trivy_fs`) + Trivy image (`trivy_image`) | HIGH/CRITICAL > 0 => pipeline KO |
  | Mauvaises pratiques de code (injections) | Debug Flask, SQLi, command injection, path traversal     | Exécution de code, fuite de fichiers        | Faible→Moy. | SAST Semgrep (`semgrep_sast`)                   | Findings ERROR/HIGH => KO        |

  **Tableau 2 – Limites de l’automatisation**

  | Risque                            | Limite / point aveugle                                          | Mesure compensatoire (humain/process)                           |
  | --------------------------------- | ---------------------------------------------------------------- | ---------------------------------------------------------------- |
  | Indisponibilité d’un microservice | Healthchecks ne voient pas les erreurs métier dans les réponses | Supervision fonctionnelle plus riche, métriques, alerting humain |
  | Régression fonctionnelle          | Tests ne couvrent pas tous les scénarios                        | Revue de code + tests d’intégration end-to-end                   |
  | Mauvaise config de staging        | Ne couvre pas les paramètres fins (timeouts, TLS, logs…)        | Revue de configuration + tests de charge                         |
  | Secret committé                   | Secrets encodés/chiffrés peuvent passer                         | Revue manuelle des fichiers sensibles + rotation régulière des secrets |
  | Vulnérabilités deps / images      | Basé sur la base CVE et la résolution des versions              | Veille sécurité, fenêtre de patching, SBOM et suivi CVE          |
  | Mauvaises pratiques de code       | Règles SAST incomplètes, risques de faux positifs/négatifs      | Revue de code ciblée sécurité + affinage progressif des règles   |
- **Partie 4 – Automatisation sécurité & gates**

  - Intégration d’au moins **4 contrôles de sécurité automatiques** dans la pipeline :
    - **Gitleaks** pour le secret scanning (`gitleaks_scan`).
    - **Semgrep** pour le SAST (`semgrep_sast`).
    - **Trivy fs** pour le scan des dépendances/code (`trivy_fs`).
    - **Trivy image** pour le scan des images Docker (`trivy_image`).
  - Chaque scanner est configuré comme **gate** : dès qu’il trouve des findings **HIGH/CRITICAL** ou des patterns interdits, le job échoue et bloque le déploiement.
  - La démonstration avant/après est faite avec :
  - Branche **`vuln-demo`** → pipeline rouge (secrets + failles + test `/discount` cassé).
  - Branche **`main`** → pipeline verte après correction (tests verts, scanners OK, staging + supervision qui passent).

### TP2 – Supervision runtime basée sur les logs

Le TP2 complète le TP1 en ajoutant une **gate de supervision post‑déploiement** qui se base sur des **logs applicatifs JSON** et un **générateur de trafic**, exécutés automatiquement dans la CI.

- **Partie A – Vérification du staging**

  - On réutilise l’environnement `compose.staging.yml` pour démarrer un staging propre :
    - `docker compose -f compose.staging.yml down -v`
    - `docker compose -f compose.staging.yml up -d --build`
  - Les endpoints de santé :
    - `http://localhost:5001/health` (service `catalog`)
    - `http://localhost:5000/health` (service `api-gateway`)
  - servent de base aux scripts de supervision et à la gate runtime.

- **Partie B – Logs JSON + Request‑Id**

  - Dans `services/catalog/app.py` et `services/api-gateway/app.py`, un **middleware Flask** (`before_request` / `after_request`) a été ajouté :
    - Si le client fournit `X-Request-Id`, il est **conservé** ; sinon, un **UUID** est généré.
    - Le header `X-Request-Id` est **renvoyé dans chaque réponse** pour permettre la corrélation.
    - Chaque requête produit **une ligne JSON** loggée sur stdout, avec au minimum :
      - `ts`, `level`, `service`, `request_id`, `method`, `path`, `status`, `latency_ms`, `query_string` (tronquée à 200 caractères).
  - Ces logs structurés sont ensuite récupérés par Docker (`docker compose logs`) et consommés par les scripts du TP2.

- **Partie C – Générateur de trafic (`monitoring/traffic.sh`)**

  - Le script `monitoring/traffic.sh` envoie un **trafic reproductible** vers le staging :
    - **Trafic normal** :
      - 30 requêtes sur `"$BASE_URL/health"` pour vérifier la disponibilité.
      - 1 requête sur `"$BASE_URL/items"` pour exercer le code métier.
    - **Mode suspect (optionnel)** activé avec `SUSPECT_MODE=1` :
      - Requêtes sur des chemins / paramètres suspects (`../`, `cmd=`) pour tester les détections.
  - Il sert à **alimenter les logs** avec un volume suffisant pour calculer des métriques (taux de 5xx, latence p95, patterns anormaux).

- **Partie D – Calcul de métriques (`monitoring/log_metrics.py`)**

  - Le script Python `monitoring/log_metrics.py` lit un fichier **JSONL** (1 JSON par ligne) et produit un **rapport agrégé** :
    - Calcul de `count_5xx` (nombre de réponses HTTP ≥ 500).
    - Calcul de la **latence p95** (`p95_latency_ms`) à partir du champ `latency_ms`.
    - Détection de patterns simples dans les paramètres de requête :
      - `patterns.path_traversal_hits` : nombre de requêtes contenant `../`.
      - `patterns.cmd_param_hits` : nombre de requêtes contenant `cmd=`.
  - Le rapport est écrit dans `reports/log_report.json` et affiché en sortie, ce qui permet d’expliquer facilement le comportement observé en staging.

- **Partie E – Gate runtime sur les logs (`monitoring/log_gate.sh`)**

  - Le script `monitoring/log_gate.sh` orchestre un **contrôle complet après déploiement** :
    1. **Smoke + supervision** : exécute `monitoring/smoke.sh` puis `monitoring/supervision.sh` sur le `BASE_URL` fourni.
    2. **Trafic** : appelle `monitoring/traffic.sh` pour générer du trafic normal (et éventuellement suspect).
    3. **Extraction des logs** :
       - Récupère les logs Docker du service (`SERVICE`, par défaut `catalog`) depuis un marqueur temporel `START_TS` (UTC) propre au run.
       - Filtre uniquement les lignes JSON vers `reports/${SERVICE}_logs.jsonl`.
    4. **Calcul des métriques** : appelle `python monitoring/log_metrics.py ...` pour produire `reports/log_report.json`.
    5. **Application des seuils** :
       - Variables configurables : `MAX_5XX` (par défaut 0), `MAX_P95_MS` (400 ms), `MAX_TRAV` (0).
       - Le script échoue (`exit 1`) si :
         - `count_5xx > MAX_5XX` (trop de 5xx),
         - ou `p95_latency_ms > MAX_P95_MS` (latence trop élevée),
         - ou `path_traversal_hits > MAX_TRAV` (trafic suspect détecté).
  - Cette gate transforme le staging en **contrôle qualité runtime** : un déploiement n’est considéré comme valide que si les métriques restent sous les seuils définis.

- **Partie F – Intégration CI de la gate runtime**

  - Le workflow GitHub Actions (`.github/workflows/ci.yml`) a été étendu avec un job `runtime_gate` :
    - **Dépendances** : il s’exécute après le job `deploy_staging_and_supervision` (tests, scanners et déploiement déjà passés).
    - **Actions** :
      - Redémarre/garantit le staging avec `docker compose -f compose.staging.yml up -d --build`.
      - Lance `monitoring/log_gate.sh` avec `BASE_URL=http://localhost:5001` et `SERVICE=catalog`.
    - **Artefacts** :
      - Le répertoire `reports/` (logs bruts + rapport JSON) est uploadé comme artefact `log-reports`, ce qui permet d’analyser facilement un échec de la gate.
  - Au final, la CI ne se contente plus de scanner le code : elle **observe le comportement réel** de l’application en staging, sur du trafic automatisé, avant de considérer le déploiement comme acceptable.
