## TP DevSecOps – Conception et Implémentation d'un Pipeline DevSecOps

### 1. Architecture applicative

- **Contexte général**: application composée de plusieurs microservices conteneurisés et exposés via une API Web.
- **Services**:
  - **api-gateway**: point d'entrée HTTP principal, expose `/health` et `/items`. Le endpoint `/items` délègue l'accès au catalogue.
  - **catalog**: microservice simple exposant un catalogue en mémoire via `/items` et un endpoint de santé `/health`.
- **Communications**:
  - **HTTP/REST**: `api-gateway` appelle `catalog` via HTTP (`CATALOG_BASE_URL`), par défaut `http://catalog:5000`.
- **Dépendances critiques**:
  - **Bibliothèques**:
    - `Flask` pour exposer les API HTTP.
    - `requests` côté `api-gateway` pour appeler le service `catalog`.
    - `gunicorn` comme serveur WSGI dans les conteneurs.
  - **Runtime**:
    - Images de base `python:3.11-slim` pour les services.
- **Points d'entrée exposés**:
  - `api-gateway`:
    - Port `5000` (staging): `GET /health`, `GET /items`.
  - `catalog`:
    - Port interne `5000`, mappé en `5001` sur l'hôte en staging: `GET /health`, `GET /items`.
- **Flux de données**:
  - Requêtes clientes externes → `api-gateway` → `catalog` (lecture du catalogue en mémoire).
  - Données sensibles: dans cet exemple, aucune donnée personnelle, seulement un petit catalogue factice.

### 2. Description détaillée du pipeline CI/CD

- **Outil**: GitLab CI (fichier `.gitlab-ci.yml` à la racine).
- **Stages**:
  - **test**: exécution des tests unitaires.
  - **build**: construction des images Docker des microservices.
  - **deploy**: déploiement sur un environnement `staging` via Docker Compose.
  - **supervision**: exécution de checks post-déploiement (smoke test + supervision).
- **Jobs principaux**:
  - **`unit_tests` (stage `test`)**:
    - Image: `python:3.11`.
    - Installe les dépendances du service `catalog` + `pytest`.
    - Exécute `pytest -q services/catalog/tests`.
    - Produit des artefacts (cache pytest) pour analyse.
  - **`build_images` (stage `build`)**:
    - Image: `docker:24.0.7` + service `docker:24.0.7-dind`.
    - Construit les images Docker locales:
      - `catalog:latest` depuis `services/catalog`.
      - `api-gateway:latest` depuis `services/api-gateway`.
  - **`deploy_staging` (stage `deploy`)**:
    - Démarre l'environnement `staging` avec:
      - `docker compose -f compose.staging.yml up -d --build`.
    - Démarre `catalog` puis `api-gateway` avec `depends_on` et `healthchecks`.
  - **`supervision` (stage `supervision`)**:
    - Image: `curlimages/curl`.
    - Ajoute `bash`, rend les scripts exécutables.
    - Exécute:
      - `monitoring/smoke.sh` (check unique sur `/health`).
      - `monitoring/supervision.sh` (plusieurs requêtes, vérification des codes HTTP).

### 3. Analyse des risques & mapping des contrôles

- **Risque 1 – indisponibilité d'un microservice**:
  - **Description**: le service `catalog` ne répond plus, ce qui impacte le `api-gateway`.
  - **Impact**: dégradation de service, erreurs 5xx côté clients.
  - **Probabilité**: moyenne.
  - **Contrôles automatisés**:
    - Endpoint `/health` sur chaque service.
    - `healthcheck` Docker dans `compose.staging.yml`.
    - Script `monitoring/smoke.sh` exécuté en CI.
  - **Gate associé**:
    - Échec du `healthcheck` ou d'un script de monitoring → job `supervision` en échec et blocage de la pipeline.
  - **Limite de l'automatisation**:
    - Ne couvre pas les erreurs métier (HTTP 200 mais payload invalide).

- **Risque 2 – régression fonctionnelle sur les endpoints clés**:
  - **Description**: une modification du code casse `/items`, `/health` ou `/discount`.
  - **Impact**: erreurs 4xx/5xx côté clients, comportement inattendu.
  - **Probabilité**: moyenne.
  - **Contrôles automatisés**:
    - Tests unitaires dans `services/catalog/tests/test_catalog.py`.
  - **Gate**:
    - Job `unit_tests`: en cas d'échec de `pytest`, le stage `test` échoue et le reste du pipeline ne s'exécute pas.
  - **Limite de l'automatisation**:
    - Couverture limitée aux cas testés, pas aux scénarios complexes d'intégration.

- **Risque 3 – mauvaise configuration de l'environnement staging**:
  - **Description**: incohérences de ports, variables d'environnement manquantes, services non démarrés.
  - **Impact**: indisponibilité de l'application en staging.
  - **Probabilité**: moyenne.
  - **Contrôles automatisés**:
    - `compose.staging.yml` unique, versionné.
    - `depends_on` + `healthchecks` pour orchestrer le démarrage.
  - **Gate**:
    - Si `docker compose` échoue, le job `deploy_staging` échoue et la supervision n'est pas exécutée.
  - **Limite de l'automatisation**:
    - Ne détecte pas les erreurs de configuration fines (timeouts, TLS, logging).

- **Risque 4 – secrets committés dans le dépôt**:
  - **Description**: clés ou tokens en dur dans le code (`SECRET_KEY`, `ADMIN_TOKEN`, etc.).
  - **Impact**: compromission de comptes ou de données.
  - **Probabilité**: moyenne.
  - **Contrôles automatisés**:
    - Job `gitleaks_scan` dans le stage `security`.
  - **Gate**:
    - Si Gitleaks trouve au moins un secret → job en échec → pipeline rouge.
  - **Limite de l'automatisation**:
    - Peut rater des secrets encodés/chiffrés ou générer des faux positifs.

- **Risque 5 – vulnérabilités dans les dépendances et les images**:
  - **Description**: librairies Python ou images Docker avec CVE non corrigées.
  - **Impact**: RCE, DoS, fuite de données.
  - **Probabilité**: moyenne.
  - **Contrôles automatisés**:
    - `trivy_fs` (scan du repo) et `trivy_image` (scan des images Docker).
  - **Gate**:
    - Si Trivy détecte au moins une vulnérabilité HIGH/CRITICAL → job en échec → pipeline rouge.
  - **Limite de l'automatisation**:
    - Couverture limitée aux CVE connues, pas aux 0-days.

- **Risque 6 – mauvaises pratiques de code (debug, injections, expos)**:
  - **Description**: endpoints avec injection SQL/commande, debug Flask activé, path traversal, etc.
  - **Impact**: exécution de code, fuite de fichiers, compromission serveur.
  - **Probabilité**: faible à moyenne.
  - **Contrôles automatisés**:
    - `semgrep_sast` configuré via `.semgrep.yml`, extensible avec d'autres règles.
  - **Gate**:
    - Si Semgrep remonte des findings de sévérité ERROR → job en échec → pipeline rouge.
  - **Limite de l'automatisation**:
    - Règles incomplètes ou trop générales, risques de faux positifs/négatifs.

### 4. Configuration des gates de sécurité

- **Gate de tests unitaires**:
  - Localisation: stage `test` / job `unit_tests`.
  - Condition de passage: tous les tests `pytest` passent (code de sortie 0).
  - Effet: empêche la construction et le déploiement si des régressions sont détectées.

- **Gate d'état de santé de l'application en staging**:
  - Localisation: stage `supervision` / job `supervision`.
  - Conditions:
    - Les scripts `monitoring/smoke.sh` et `monitoring/supervision.sh` retournent un code de sortie 0.
    - Toutes les requêtes `/health` renvoient HTTP 200 sur plusieurs itérations.
  - Effet:
    - Si un check échoue, le pipeline est marqué en échec, ce qui bloque une éventuelle promotion vers un autre environnement.

- **Gates de sécurité (scanners)**:
  - **Secret scanning – Gitleaks**:
    - Job `gitleaks_scan` (stage `security`), pipeline rouge si un secret est trouvé.
  - **SAST – Semgrep**:
    - Job `semgrep_sast` (stage `security`), pipeline rouge si des patterns interdits sont détectés.
  - **SCA / dépendances – Trivy filesystem**:
    - Job `trivy_fs` (stage `security`), pipeline rouge si vulnérabilités HIGH/CRITICAL.
  - **Container scanning – Trivy image**:
    - Job `trivy_image` (stage `security`), pipeline rouge si vulnérabilités HIGH/CRITICAL dans les images.

### 5. Guide de déploiement et supervision

- **Démarrage local (développeur)**:
  - Prérequis: Docker + Docker Compose.
  - Commande:
    - `docker compose -f compose.staging.yml up -d --build`
  - Vérifications manuelles:
    - `curl http://localhost:5001/health` (catalog).
    - `curl http://localhost:5000/health` (api-gateway).
    - `curl http://localhost:5000/items` (vérifier qu'une liste d'items est renvoyée).

- **Supervision minimale**:
  - Scripts:
    - `monitoring/smoke.sh`: vérifie une fois `/health` avec `curl`.
    - `monitoring/supervision.sh`: exécute plusieurs requêtes `/health` et échoue si un code autre que 200 est rencontré.
  - Exécution:
    - En CI via le stage `supervision`.
    - Manuellement en local:
      - `BASE_URL=http://localhost:5001 bash monitoring/smoke.sh`
      - `BASE_URL=http://localhost:5001 bash monitoring/supervision.sh`

### 6. Retour d'expérience et améliorations possibles

- **Points positifs**:
  - Pipeline simple et lisible, avec des stages clairs (`test`, `build`, `deploy`, `supervision`).
  - Environnement `staging` reproductible via un seul `docker compose up`.
  - Mise en place de premiers gates de qualité et disponibilité (tests unitaires + supervision).

- **Limitations**:
  - Pas de scans de sécurité avancés (SAST, scan de dépendances, container scanning, secret scanning).
  - Pas de gestion de configuration sécurisée (secrets, variables chiffrées).
  - Pas de monitoring centralisé (logs agrégés, métriques, alerting).

- **Améliorations possibles**:
  - Ajouter un job SAST (par ex. `bandit` pour Python) dans le stage `test`.
  - Ajouter un scan de dépendances (par ex. `pip-audit`) dans le stage `build`.
  - Ajouter un scan d'images Docker (par ex. `trivy`) après la construction des images.
  - Intégrer des tableaux de bord de monitoring (Prometheus/Grafana) et une alerte sur l'échec des scripts de supervision.

### Annexe A — Détails d'implémentation

#### A.1 Microservices et endpoints

- **`services/api-gateway/app.py`**  
  - Application Flask jouant le rôle d’API Gateway.  
  - Endpoints principaux :
    - `GET /health` : renvoie un JSON `{ "status": "ok", "service": "api-gateway" }`, utilisé pour :
      - les healthchecks Docker,
      - les scripts de supervision,
      - les tests manuels (curl / navigateur).
    - `GET /items` : endpoint exposé aux clients qui :
      - appelle le service `catalog` via `requests.get(CATALOG_BASE_URL + "/items")`,
      - renvoie la réponse JSON du catalogue au client final,
      - renvoie `503` avec `{ "error": "catalog_unavailable" }` si le catalogue ne répond pas (gestion de la dépendance).
  - La variable d’environnement `CATALOG_BASE_URL` est utilisée pour injecter l’URL du service `catalog` (par défaut `http://catalog:5000` en staging).

- **`services/catalog/app.py`**  
  - Application Flask simple qui simule un catalogue de produits en mémoire.  
  - Endpoints :
    - `GET /health` : renvoie `{ "status": "ok", "service": "catalog" }`.  
    - `GET /items` : renvoie une liste d’objets `{id, name, price}` stockés dans une liste Python `CATALOG_ITEMS`.  
    - `POST /discount` : prend un JSON `{ "pct": 10 }` et applique une réduction sur le premier produit de la liste :
      - lit `pct` dans le body JSON,
      - calcule `new_price = price * (100 - pct) / 100`,
      - renvoie `{ "new_price": <valeur> }` avec HTTP 200.  
    - Cet endpoint `/discount` est au cœur du scénario de test unitaire rouge/vert évoqué dans l’énoncé (branche vulnérable vs corrigée).

#### A.2 Docker et environnement de staging

- **Images Docker des microservices**  
  - `services/api-gateway/Dockerfile` et `services/catalog/Dockerfile` :
    - Basées sur `python:3.11-slim`.
    - Installation des dépendances à partir de `requirements.txt` (`Flask`, `requests`, `gunicorn`).
    - Installation de `curl` pour permettre les healthchecks Docker (`curl -f http://localhost:5000/health`).
    - Lancement de l’application avec `gunicorn app:app -b 0.0.0.0:5000`.

- **`compose.staging.yml`**  
  - Définit l’environnement complet de staging avec deux services :
    - `catalog` :
      - `build: ./services/catalog`.
      - `ports: "5001:5000"` pour exposer le service sur l’hôte.
      - `environment: FLASK_ENV=production`.
      - `healthcheck` :
        - `test: ["CMD", "curl", "-f", "http://localhost:5000/health"]`.
        - `interval: 10s`, `timeout: 3s`, `retries: 5`.
    - `api-gateway` :
      - `build: ./services/api-gateway`.
      - `ports: "5000:5000"`.
      - `environment` : `CATALOG_BASE_URL=http://catalog:5000`.
      - `depends_on` sur `catalog` avec condition `service_healthy` :
        - garantit que `api-gateway` ne démarre qu’une fois `catalog` sain.
      - `healthcheck` identique sur `http://localhost:5000/health`.
  - Un seul `docker compose -f compose.staging.yml up -d --build` permet de démarrer tout l’environnement de démonstration.

#### A.3 CI/CD GitHub Actions

- **Workflow `ci.yml`** (équivalent de la structure proposée dans l’énoncé, mais adapté à GitHub Actions) :
  - **Job `unit_tests`** :
    - Runners `ubuntu-latest`.
    - Installe Python 3.11.
    - `pip install -r services/catalog/requirements.txt pytest`.
    - Définit `PYTHONPATH=.` pour que `from services.catalog.app import app` fonctionne.
    - Lance `python -m pytest -q services/catalog/tests`.
  - **Job `gitleaks_scan`** :
    - Utilise `gitleaks/gitleaks-action@v2`.
    - Commande `gitleaks detect --no-git -v` pour scanner le contenu du repo à la recherche de secrets.
  - **Job `semgrep_sast`** :
    - Utilise `returntocorp/semgrep-action@v1` avec la config `.semgrep.yml`.
    - Actuellement, une règle exemple (`flask-debug`) détecte `app.run(..., debug=True, ...)`, mais la config est extensible à d’autres patterns (SQLi, command injection…).
  - **Job `trivy_fs`** :
    - Utilise `aquasecurity/trivy-action` en mode `fs` (scan du filesystem).
    - Paramètres : `severity: CRITICAL,HIGH`, `exit-code: "1"` → la présence d’au moins une vulnérabilité HIGH/CRITICAL fait échouer le job.
    - Produit un rapport texte `trivy-fs.txt` uploadé en artefact.
  - **Job `trivy_image`** :
    - Dépend de `unit_tests`.
    - Construit les images Docker `catalog:latest` et `api-gateway:latest`.
    - Scanne chaque image avec Trivy (`scan-type: image`, sévérité HIGH/CRITICAL, `exit-code: "1"`).
    - Upload les rapports en artefacts (`trivy-image-catalog.txt`, `trivy-image-api-gateway.txt`).
  - **Job `deploy_staging_and_supervision`** :
    - Ne s’exécute que si tous les jobs précédents (`unit_tests`, `gitleaks_scan`, `semgrep_sast`, `trivy_fs`, `trivy_image`) sont verts.
    - Démarre le staging via `docker compose -f compose.staging.yml up -d --build`.
    - Attends quelques secondes, puis vérifie les endpoints `/health` des deux services (`curl -fsS http://localhost:5001/health` et `/5000/health`).
    - Rend les scripts exécutables, puis lance :
      - `BASE_URL=http://localhost:5000 bash monitoring/smoke.sh`.
      - `BASE_URL=http://localhost:5000 bash monitoring/supervision.sh`.
    - Upload `smoke.json` comme artefact pour garder une trace du smoke test.

#### A.4 Scripts de smoke test et supervision

- **`monitoring/smoke.sh`** :
  - Active un mode strict : `set -euo pipefail` (échec immédiat en cas d’erreur).
  - Lit l’URL de base dans `BASE_URL` (par défaut `http://localhost:5001`).
  - Appelle `curl -fsS "$BASE_URL/health"` :
    - `-f` : échoue si code HTTP ≥ 400.
    - `-sS` : mode silencieux mais garde les erreurs.
  - Sauvegarde la réponse JSON dans `smoke.json` via `tee`, ce qui permet :
    - de vérifier manuellement le contenu,
    - de conserver le fichier comme artefact CI.

- **`monitoring/supervision.sh`** :
  - Même mode strict (`set -euo pipefail`).
  - Boucle `for i in $(seq 1 10); do ... done` pour envoyer **10 requêtes** vers `"$BASE_URL/health"`.
  - Pour chaque requête :
    - `curl -s -o /dev/null -w "%{http_code}"` récupère uniquement le code HTTP.
    - Si le code ≠ 200, le script affiche un message d’erreur et `exit 1`.
    - Sinon, il attend 1 seconde avant la requête suivante.
  - À la fin, si toutes les requêtes sont passées : affiche `"OK: supervision checks passed"`.
  - Ce script joue le rôle de **mini DAST très basique** centré sur la disponibilité (codes HTTP et stabilité).

#### A.5 Branches `main` et `vuln-demo`

- **Branche `main` (corrigée)** :
  - Contient le code propre dans `services/catalog/app.py` (pas de debug Flask, pas de vulnérabilités évidentes, endpoint `/discount` corrigé).
  - Les tests unitaires de `services/catalog/tests/test_catalog.py` sont verts (`3 passed`).
  - Les scanners (`gitleaks`, `semgrep`, `trivy_fs`, `trivy_image`) permettent de démontrer qu’aucune faille critique simple n’est détectée sur cet état du code.
  - Le staging est déployé et les scripts de supervision sont exécutés avec succès (pipeline quasi intégralement verte, à l’exception possible de Trivy image selon l’état du registre d’images).

- **Branche `vuln-demo` (vulnérable)** :
  - Sert de **support pédagogique** pour montrer la détection des failles :
    - secrets en dur (`SECRET_KEY`, `ADMIN_TOKEN`),
    - injections SQL/commandes,
    - path traversal sur les fichiers,
    - endpoint `/discount` buggé qui déclenche une erreur serveur,
    - debug Flask activé.
  - Sur cette branche, plusieurs jobs de la pipeline échouent intentionnellement :
    - `unit_tests` (erreur sur `/discount`),
    - `semgrep_sast` (détection de mauvaises pratiques),
    - potentiellement Trivy et/ou Gitleaks selon le code conservé.
  - Cela illustre clairement le **avant / après** attendu par le TP :
    - pipeline rouge sur `vuln-demo` → gate de sécurité qui bloque,
    - pipeline verte sur `main` → code et configuration remédiés.