## TP DevSecOps – Microservices & Sécurité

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

Pendant la soutenance, tu peux montrer :

- Le pipeline `.gitlab-ci.yml` et les stages (`test`, `security`, `build`, `deploy`, `supervision`).
- Les jobs de sécurité (Gitleaks, Semgrep, Trivy fs, Trivy image) et leurs gates.
- Le staging lancé automatiquement, puis les logs de `smoke.sh` / `supervision.sh` (artefact `smoke.json`).

### Résumé des 4 parties du TP (pour la soutenance)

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
