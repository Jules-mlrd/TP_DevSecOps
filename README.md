<p align="center">
  <picture><source media="(prefers-color-scheme: dark)" srcset=".github/assets/banner-dark.webp"><img src=".github/assets/banner-light.webp" alt="DevSecOps pipeline: two Flask microservices behind security and runtime gates" width="100%"></picture>
</p>

My implementation of the **DevSecOps lab** of the ESME engineering course (the assignment itself is not included).
Two small Flask microservices are built, scanned, deployed to a staging environment and observed at runtime by a CI/CD
pipeline in which every control is a **gate**: if it fails, nothing goes further.

Full write-up in French, with the risk analysis: [README.fr.md](README.fr.md).

## Architecture

```mermaid
flowchart LR
  C["Client"] -->|"HTTP · /health · /items"| G["api-gateway<br/>Flask · :5000"]
  G -->|"REST · CATALOG_BASE_URL"| K["catalog<br/>Flask · :5001"]
  subgraph staging["Docker Compose staging"]
    G
    K
  end
```

Each request gets an `X-Request-Id` (kept from the client or generated) and produces one **JSON log line** with the
service, method, path, status and latency, so a request can be followed across both services.

## The pipeline

```mermaid
flowchart LR
  T["Unit tests<br/>pytest"] --> D
  S["Secrets<br/>Gitleaks"] --> D
  A["SAST<br/>Semgrep"] --> D
  F["Dependencies<br/>Trivy fs"] --> D
  I["Docker images<br/>Trivy image"] --> D
  D["Deploy staging<br/>+ smoke and supervision"] --> R["Runtime gate<br/>on JSON logs"]
```

| Control | Tool | The job fails when |
|---|---|---|
| Regression | pytest on the catalog service | a test fails |
| Committed secret | Gitleaks | any finding |
| Unsafe code (injection, debug mode, path traversal) | Semgrep | an error-level finding |
| Vulnerable dependency or base image | Trivy (filesystem and image) | a HIGH or CRITICAL CVE |
| Broken staging | Docker health checks, `smoke.sh`, `supervision.sh` | a check fails |
| Bad behaviour at runtime | `log_gate.sh` | 5xx responses, p95 latency above 400 ms, or path-traversal attempts in the logs |

The **runtime gate** replays reproducible traffic against staging (`traffic.sh`, with an optional suspicious mode),
extracts the JSON logs of the run, computes the 5xx count, the p95 latency and simple attack patterns
(`log_metrics.py`), and fails the pipeline above the thresholds. The reports are uploaded as build artefacts.

## Before and after

The `vuln-demo` branch keeps the vulnerable version of the catalog service (hard-coded secret, unsafe code, a broken
`/discount` endpoint): its pipeline is expected to go **red**. `main` holds the fixed version and is expected to go
**green**, from the unit tests to the runtime gate.

## Run it locally

```bash
docker compose -f compose.staging.yml up -d --build
curl http://localhost:5000/items                                  # through the gateway
BASE_URL=http://localhost:5001 bash monitoring/smoke.sh           # smoke test
BASE_URL=http://localhost:5001 SERVICE=catalog bash monitoring/log_gate.sh   # runtime gate
```

## What I learned

- Turning security checks into **blocking gates** rather than reports nobody reads.
- The **limits of automation**: scanners miss business-logic errors, encoded secrets and anything outside their rule
  sets, so each automated control is paired with a human or process measure in the risk analysis.
- Using **structured logs** as a test oracle after deployment.

<details>
<summary>🇫🇷 En bref</summary>

TP DevSecOps de l'ESME : deux microservices Flask conteneurisés, une chaîne CI/CD GitHub Actions dont chaque contrôle
bloque la suite (tests, Gitleaks, Semgrep, Trivy, staging Docker Compose, supervision), et une gate d'exécution qui
analyse les logs JSON produits par un trafic reproductible. Démonstration avant/après avec la branche `vuln-demo`.
Rapport complet et analyse des risques : [README.fr.md](README.fr.md).

</details>
