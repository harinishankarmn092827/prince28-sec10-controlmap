# ControlMap

[![CI](https://github.com/harinishankarmn092827/prince28-sec10-controlmap/actions/workflows/ci.yml/badge.svg)](https://github.com/harinishankarmn092827/prince28-sec10-controlmap/actions/workflows/ci.yml)
[![GitHub Repository](https://img.shields.io/badge/GitHub-ControlMap-blue?logo=github)](https://github.com/harinishankarmn092827/prince28-sec10-controlmap)

**Cybersecurity Framework Crosswalk and Audit Evidence Mapping**

> **Project status:** Backend, evidence retrieval, and embedding evaluation implemented. Local tests and lint checks pass.
>
> **Deployment status:** The Render instance is currently suspended because its free usage limit has been reached. The application can be run locally using Docker Compose.

**Repository:** [prince28-sec10-controlmap](https://github.com/harinishankarmn092827/prince28-sec10-controlmap)

**Live API URL:** https://prince28-sec10-controlmap.onrender.com

The live API, Swagger UI, health check, and readiness check may be unavailable while the Render service is suspended.

---

## Table of Contents

- [Overview](#overview)
- [Problem Statement](#problem-statement)
- [Project Objectives](#project-objectives)
- [Target Users](#target-users)
- [Key Features](#key-features)
- [Technology Stack](#technology-stack)
- [Architecture](#architecture)
- [Run Locally with Docker Compose](#run-locally-with-docker-compose)
- [API Endpoints](#api-endpoints)
- [Running Tests](#running-tests)
- [Retrieval and Embedding Evaluation](#retrieval-and-embedding-evaluation)
- [CI/CD Pipeline](#cicd-pipeline)
- [Data Sources](#data-sources)
- [Project Structure](#project-structure)
- [Evaluation Targets](#evaluation-targets)
- [Important Design Principles](#important-design-principles)
- [Deployment and Monitoring](#deployment-and-monitoring)
- [Regulatory Disclaimer](#regulatory-disclaimer)
- [License](#license)

---

## Overview

ControlMap is a cybersecurity compliance mapping application designed to help Governance, Risk, and Compliance (GRC) analysts understand relationships between security controls across multiple cybersecurity frameworks.

The project focuses on helping stockbroking organizations prepare for cybersecurity audits under the Securities and Exchange Board of India's (SEBI) Cybersecurity and Cyber Resilience Framework (CSCRF), while maintaining alignment with NIST cybersecurity frameworks.

ControlMap combines structured regulatory data, document processing, evidence retrieval, and an AI-assisted chat workflow to support control research and audit preparation.

## Problem Statement

Organizations must interpret and maintain alignment with multiple cybersecurity frameworks, including:

- NIST Cybersecurity Framework (CSF) 2.0.
- NIST Special Publication 800-53 Revision 5.
- SEBI Cybersecurity and Cyber Resilience Framework (CSCRF).

These frameworks describe related security objectives using different terminology, identifiers, and control structures.

Manual cross-framework mapping can lead to inconsistent interpretations, missed relationships, and incorrect regulatory applicability assessments.

ControlMap aims to make this process more structured by organizing framework data, retrieving relevant evidence, and supporting evidence-grounded explanations.

## Project Objectives

- Map security requirements across NIST CSF 2.0, NIST SP 800-53 Revision 5, and SEBI CSCRF.
- Identify relevant relationships between controls across frameworks.
- Support applicability assessment based on SEBI entity category.
- Help analysts identify documentation and evidence relevant to audit preparation.
- Retrieve relevant control evidence for user questions.
- Evaluate retrieval quality using defined evaluation queries and metrics.
- Reduce unsupported regulatory claims through evidence-grounded AI assistance.

## Target Users

The primary user persona is a GRC analyst at a mid-sized stockbroking organization in Chennai preparing for its first SEBI CSCRF audit while the parent group reports against NIST CSF.

Other potential users include cybersecurity compliance teams, risk analysts, internal auditors, and organizations maintaining alignment with multiple security frameworks.

## Key Features

### 1. Framework and Document Processing

Processes cybersecurity and regulatory source documents into structured, searchable records.

### 2. Control and Evidence Retrieval

Retrieves relevant control information and reference evidence in response to user queries.

### 3. Lexical Evidence Retrieval

Uses a weighted lexical retrieval approach with text normalization to identify relevant evidence for evaluation queries.

### 4. AI-Assisted Chat

Integrates retrieved reference evidence into the chat workflow to help ground responses in available source material.

The presence of reference evidence does not guarantee that every generated answer is correct. Regulatory claims must still be verified against authoritative documents.

### 5. Embedding Model Evaluation

Provides an evaluation script for comparing Gemini embedding models using retrieval metrics and an embedding cache.

### 6. Automated Testing and Code Quality

Uses pytest and Ruff to validate application behavior and maintain code quality.

### 7. Containerized Development

Uses Docker Compose to run the API, PostgreSQL, Redis, and worker services configured by the project.

---

## Technology Stack

| Technology | Purpose |
|---|---|
| Python 3.13 | Application development |
| FastAPI | REST API |
| SQLAlchemy | Database ORM |
| PostgreSQL | Relational data storage |
| pgvector | Vector database capabilities |
| Alembic | Database schema migrations |
| Redis | Caching and supporting infrastructure |
| Docker | Containerization |
| Docker Compose | Local multi-service orchestration |
| uv | Python dependency management |
| pytest | Automated testing |
| pytest-cov | Test coverage reporting |
| Ruff | Linting and code quality |
| Git | Version control |
| GitHub | Source code management |
| GitHub Actions | CI/CD automation |
| GitHub Container Registry | Container image publishing |
| Render | Application hosting |
| UptimeRobot | External uptime monitoring |

---

## Architecture

ControlMap uses a containerized backend architecture.

**API layer:** FastAPI exposes application endpoints.

**Data layer:** PostgreSQL stores application records and supports the configured database functionality.

**Vector capabilities:** pgvector supports vector storage and similarity-search use cases.

**Cache and supporting services:** Redis and the configured worker provide supporting infrastructure.

**Migration layer:** Alembic manages database schema migrations.

**Retrieval layer:** The retrieval service identifies relevant evidence for user queries.

**Evaluation layer:** Evaluation scripts measure retrieval performance and compare embedding models.

**Quality assurance:** GitHub Actions runs automated code checks and tests.

**Deployment:** A GitHub Actions workflow is configured to trigger and verify Render deployments when its prerequisites are satisfied.

---

## Run Locally with Docker Compose

### Prerequisites

Install:

- Git
- Docker Desktop
- Python 3.13 and `uv` for local development outside containers

Docker Desktop must be running before you start the application.

### 1. Clone the repository

```bash
git clone https://github.com/harinishankarmn092827/prince28-sec10-controlmap.git
cd prince28-sec10-controlmap
```

### 2. Configure environment variables

Review the project's environment configuration and required settings.

Create a local `.env` file if required by the Docker Compose configuration. Supply your own valid credentials and API keys for the integrations you intend to use.

**Security:** Never commit `.env` files, API keys, database passwords, or other secrets to GitHub.

### 3. Start the application

From the repository root, run:

```bash
docker compose up --build -d
```

### 4. Check container status

```bash
docker compose ps
```

Wait until the relevant services have started and report healthy status where health checks are configured.

### 5. View API logs

```bash
docker compose logs -f api
```

If a service fails to start, inspect its logs to identify the problem.

### 6. Access the local API

| Resource | URL |
|---|---|
| API base | http://localhost:8000 |
| Swagger UI | http://localhost:8000/docs |
| Health check | http://localhost:8000/health |
| Readiness check | http://localhost:8000/ready |

The availability and response format of individual endpoints depend on the running application configuration.

### 7. Stop the application

```bash
docker compose down
```

To stop the services and remove their associated persistent volumes:

```bash
docker compose down -v
```

**Warning:** The `-v` option deletes the associated persisted database and cache data. Use it only when you intend to remove that data.

---

## API Endpoints

The application provides API endpoints for its configured functionality.

| Endpoint | Purpose |
|---|---|
| `/docs` | Interactive Swagger API documentation |
| `/health` | Application health and deployment information |
| `/ready` | Readiness check |

Additional application endpoints are documented in the FastAPI Swagger interface.

### Health Check Response

A healthy deployment may return a response similar to:

```json
{
  "status": "healthy",
  "version": "v1",
  "commit": "<deployed-commit-sha>"
}
```

The actual response depends on the running version. This example illustrates the expected response format; it is not a claim that the currently suspended Render instance is healthy.

---

## Running Tests

Install the project's development dependencies:

```bash
uv sync --all-groups
```

### Run unit tests

```bash
uv run python -m pytest tests/unit -v
```

### Run integration tests

Configure an isolated PostgreSQL test database using `TEST_DATABASE_URL` before running the integration suite.

```bash
uv run python -m pytest tests/integration -v
```

### Run all tests

```bash
uv run pytest -q
```

### Run Ruff

```bash
uv run ruff check .
```

### Generate a coverage report

```bash
uv run python -m pytest tests/unit --cov=app --cov=scripts --cov-report=term-missing --cov-report=html
```

The HTML coverage report is generated at:

```text
htmlcov/index.html
```

### Latest local verification

The latest recorded local verification completed with:

- **180 tests passed**
- **Ruff checks passed**

These results describe the local verification run. The CI workflow independently validates changes in GitHub Actions.

---

## Retrieval and Embedding Evaluation

ControlMap includes evaluation tooling for retrieval quality and embedding model comparison.

### Retrieval Evaluation

The retrieval evaluation uses a dataset of controls and associated queries to measure whether relevant controls appear in the retrieved results.

The evaluation reports:

- **Hit@5:** Whether a relevant result appears among the top five retrieved results.
- **Mean Reciprocal Rank (MRR):** How highly the first relevant result is ranked, averaged across queries.

The committed retrieval evaluation results report the following baseline and updated results:

| Metric | Baseline | Updated lexical retrieval |
|---|---:|---:|
| Hit@5 | 0.800 | 1.000 |
| MRR | 0.733 | 0.950 |

These results were obtained using the project's evaluation dataset of 20 controls and 10 queries. They should not be interpreted as universal retrieval accuracy or proof of regulatory mapping correctness.

**Evaluation results:** [`app/evaluation/retrieval_eval_results.json`](app/evaluation/retrieval_eval_results.json)

### Embedding Model Comparison

ControlMap includes an evaluation script for comparing these embedding models:

- `gemini-embedding-001`
- `gemini-embedding-2`

The recorded evaluation uses 3072-dimensional embeddings and evaluates retrieval against 20 controls and 10 queries.

| Metric | `gemini-embedding-001` | `gemini-embedding-2` |
|---|---:|---:|
| Hit@5 | 1.000 | 1.000 |
| MRR | 1.000 | 1.000 |

Both models achieved perfect scores on this particular evaluation dataset.

The dataset is small, so the results should be treated as an initial comparison rather than evidence that the models will perform equally well on larger or more diverse regulatory datasets.

### Embedding Cache

The embedding workflow includes cache support to avoid generating duplicate embeddings for previously processed content.

The recorded evaluation reported zero newly inserted embeddings on the second run for each model.

The cache results depend on the existing cache state. A run that inserts zero new records does not necessarily mean that no API requests or embedding generation occurred during an earlier run.

### Run the embedding evaluation

From the repository root:

```powershell
$root = (Get-Location).Path
$env:PYTHONPATH = "$root;$root\src"
uv run python -u scripts/evaluate_embedding_models.py
Remove-Item Env:PYTHONPATH -ErrorAction SilentlyContinue
```

The script uses configured embedding API credentials and may incur API usage charges. API quotas and model availability can affect execution.

The results are written to:

```text
app/evaluation/embedding_model_eval_results.json
```

**Existing evaluation results:**

- [`embedding_model_eval_results.json`](app/evaluation/embedding_model_eval_results.json)
- [`retrieval_eval_results.json`](app/evaluation/retrieval_eval_results.json)
- [`EMBEDDING_COMPARISON.md`](docs/EMBEDDING_COMPARISON.md)

---

## CI/CD Pipeline

ControlMap uses GitHub Actions to automate code validation and deployment-related tasks.

### Continuous Integration

Workflow: `.github/workflows/ci.yml`

The configured workflow:

1. Checks out the repository.
2. Installs the required Python and `uv` tooling.
3. Installs project dependencies.
4. Runs Ruff.
5. Runs automated tests against a PostgreSQL service.
6. Builds and publishes the Docker image to GitHub Container Registry for qualifying pushes to `main`.

### Continuous Deployment

Workflow: `.github/workflows/cd.yml`

The workflow is configured to:

1. Run after the specified CI workflow completes successfully on `main`.
2. Trigger a Render deployment using a configured deployment hook.
3. Check the application's health endpoint.
4. Verify the deployed commit and application version.

Deployment verification depends on the hosting service being available and the required GitHub secret being correctly configured.

**Current limitation:** The Render instance is suspended because its free usage limit has been reached. Consequently, the deployment workflow may fail even when the CI workflow passes.

### Nightly Health Check

Workflow: `.github/workflows/nightly-health.yml`

This workflow is configured for scheduled health checks and supports manual execution as defined by the workflow.

### Branch Protection

The `main` branch uses repository rules that require pull requests and the configured CI status checks before changes can be merged.

### Workflow Runs

View the repository's CI/CD runs:

[ControlMap GitHub Actions](https://github.com/harinishankarmn092827/prince28-sec10-controlmap/actions)

---

## Data Sources

The project references cybersecurity and regulatory sources including:

- NIST Cybersecurity Framework (CSF) 2.0.
- NIST SP 800-53 Revision 5.
- NIST OSCAL content.
- NIST CPRT/OLIR mappings.
- SEBI CSCRF circulars and applicable clarifications.
- CERT-In Directions 2022.

Regulatory documents can change. Always verify the applicable version against the relevant official source before using a mapping or recommendation in an audit.

---

## Project Structure

The following is a simplified view of the repository:

```text
prince28-sec10-controlmap/
├── .github/
│   └── workflows/
│       ├── ci.yml
│       ├── cd.yml
│       └── nightly-health.yml
├── app/
│   ├── api/
│   ├── core/
│   ├── data/
│   ├── database/
│   ├── evaluation/
│   ├── models/
│   └── services/
├── data/
├── docs/
│   ├── CAPACITY.md
│   ├── EMBEDDING_COMPARISON.md
│   ├── INGEST_REPORT.md
│   ├── QUESTIONS.md
│   └── REQUIREMENTS.md
├── eval/
├── migrations/
│   └── versions/
├── scripts/
├── src/
│   └── controlmap/
├── tests/
│   ├── integration/
│   └── unit/
├── Dockerfile
├── docker-compose.yml
├── alembic.ini
├── pyproject.toml
├── uv.lock
└── README.md
```

This tree is a high-level overview; individual files and directories may change as development continues.

---

## Evaluation Targets

The original project defines the following broader evaluation targets:

| Metric | Target |
|---|---|
| Crosswalk mapping agreement | At least 90% across 60 controls |
| Entity-category applicability accuracy | At least 95% across 40 questions |

These are **project targets, not verified achievements**. They require dedicated ground-truth datasets and evaluation before being reported as achieved.

The retrieval and embedding metrics above measure retrieval performance; they do not establish crosswalk mapping agreement or regulatory applicability accuracy.

---

## Important Design Principles

### Evidence-grounded answers

The AI model should use available reference evidence when answering questions about controls and regulatory requirements.

### No invented regulatory requirements

The model must not independently invent control identifiers, regulatory requirements, framework mappings, or applicability decisions.

### Traceability

Where possible, results should be traceable to the source documents and structured data used to produce them.

### Entity-category awareness

Regulatory applicability must identify the relevant SEBI entity category and be verified against authoritative requirements.

### Human verification

Retrieved evidence and generated explanations support analyst work; they do not replace regulatory interpretation or professional audit judgment.

---

## Deployment and Monitoring

The application has been configured for Render hosting, with GitHub Actions handling deployment triggers and health verification.

### Deployment URL

https://prince28-sec10-controlmap.onrender.com

### Monitoring

The project has a configured UptimeRobot monitor for:

`https://prince28-sec10-controlmap.onrender.com/health`

The monitor is intended to check HTTP availability at five-minute intervals.

The monitor's current status and historical uptime must be verified in the UptimeRobot dashboard. A previously reported healthy status does not establish current availability.

### Current deployment limitation

The Render dashboard reported that the free usage limit had been reached and that the service was suspended until the next billing period unless the compute plan was upgraded.

Until the service resumes and passes its health checks, use the local Docker Compose setup to run and demonstrate the application.

---

## Regulatory Disclaimer

ControlMap provides cybersecurity compliance mapping assistance and evidence recommendations. It does not guarantee regulatory compliance, establish legal interpretations, or predict audit outcomes.

All mappings, applicability assessments, and regulatory explanations must be checked against current official documents and reviewed by appropriately qualified personnel.

---

## License

A license has not yet been selected. Unless a license is added to the repository, reuse and redistribution remain subject to applicable copyright law.