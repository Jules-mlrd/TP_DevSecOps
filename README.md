## TP DevSecOps – Microservices & Sécurité

Ce dépôt contient l'implémentation complète du TP décrit dans `TP1_DevSecOps.pdf`.
Il est prêt à être présenté (architecture, pipeline CI/CD, contrôles de sécurité et démonstration avant/après).

### Structure principale

- `services/api-gateway` : microservice Flask jouant le rôle d'API gateway (`/health`, `/items`).
- `services/catalog` : microservice Flask de catalogue (`/health`, `/items`, `/discount` corrigé).
- `services/catalog_vuln` : version vulnérable du microservice (à utiliser sur une branche `vuln-demo`).
- `monitoring/` : scripts `smoke.sh` et `supervision.sh` exécutés en CI.
- `compose.staging.yml` : environnement Docker Compose pour le staging.
- `.gitlab-ci.yml` : pipeline GitLab avec tests, scanners sécurité, déploiement et supervision (option GitLab).
- `.github/workflows/ci.yml` : pipeline GitHub Actions équivalente (option GitHub).
- `docs/TP-DevSecOps.md` : document du TP.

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
   - Créer une branche : `git checkout -b vuln-demo`.
   - Remplacer `services/catalog/app.py` par le contenu de `services/catalog_vuln/app.py`.
   - Committer et pousser.
   - Résultat attendu : **pipeline rouge** (secrets, SAST, vulnérabilités, test `/discount` qui casse).

2. **Branche corrigée (main)** :
   - Sur `main`, garder le code actuel dans `services/catalog/app.py` et les tests dans `services/catalog/tests/test_catalog.py`.
   - Résultat attendu : **pipeline verte** (tous les jobs passent, y compris les scanners et la supervision).

Pendant la soutenance, tu peux montrer :

- Le pipeline `.gitlab-ci.yml` et les stages (`test`, `security`, `build`, `deploy`, `supervision`).
- Les jobs de sécurité (Gitleaks, Semgrep, Trivy fs, Trivy image) et leurs gates.
- Le staging lancé automatiquement, puis les logs de `smoke.sh` / `supervision.sh` (artefact `smoke.json`). 

