# PQC Readiness Scanner Design

## Purpose

Extend the current migration scanner pattern so customers can run a focused `PQC readiness` assessment alongside existing `PII` analysis without mixing the two domains by default.

The core product distinction is:

- `PII scan`: where sensitive data is referenced and which code paths are likely migration targets for CRDP or JDBC-based protection
- `PQC scan`: where quantum-vulnerable public-key cryptography is used and what level of migration effort is likely required

This keeps the tool simple to explain while allowing combined scans for broader architecture reviews.

## Recommended CLI Model

Keep one application and add analyzer selection instead of creating a completely separate product.

### Default behavior

```powershell
python app.py C:\visualcode\migration\sample_code `
  --scan pii `
  --custom-patterns C:\visualcode\migration\custom-patterns.example.json `
  --json-out C:\visualcode\migration\pii-impact-report.json `
  --json-summary-out C:\visualcode\migration\pii-impact-summary.json `
  --json-file-reports-out C:\visualcode\migration\pii-file-reports.json `
  --csv-file-reports-out C:\visualcode\migration\pii-file-reports.csv `
  --csv-out C:\visualcode\migration\likely-change-targets.csv `
  --include-file-reports
```

### PQC-only run

```powershell
python app.py C:\visualcode\migration\sample_code `
  --scan pqc `
  --json-out C:\visualcode\migration\pqc-impact-report.json `
  --json-summary-out C:\visualcode\migration\pqc-impact-summary.json `
  --json-file-reports-out C:\visualcode\migration\pqc-file-reports.json `
  --csv-file-reports-out C:\visualcode\migration\pqc-file-reports.csv `
  --csv-out C:\visualcode\migration\pqc-change-targets.csv `
  --include-file-reports
```

### Combined run

```powershell
python app.py C:\visualcode\migration\sample_code `
  --scan pii,pqc `
  --custom-patterns C:\visualcode\migration\custom-patterns.example.json `
  --json-out C:\visualcode\migration\combined-impact-report.json `
  --json-summary-out C:\visualcode\migration\combined-impact-summary.json `
  --json-file-reports-out C:\visualcode\migration\combined-file-reports.json `
  --csv-file-reports-out C:\visualcode\migration\combined-file-reports.csv `
  --csv-out C:\visualcode\migration\combined-change-targets.csv `
  --include-file-reports
```

### Why not make PQC automatic?

- Existing PII workflows stay stable
- PII and PQC findings have different remediation meaning
- Complexity scoring is different for each domain
- Customers can choose a narrow or broad scan without surprise output changes

## Scope

### Phase 1

Phase 1 should stay intentionally simple:

- Java, JavaScript, TypeScript, Python, YAML, JSON, XML, properties, shell, Docker, Kubernetes manifests
- deterministic source and config scanning
- frontend vs backend vs infra/config vs test/docs classification
- file and line-level findings
- low/medium/high migration complexity scoring
- JSON, summary JSON, file report JSON, and CSV outputs

### Phase 2

- .NET and Go
- SSH, code signing, KMS/HSM asymmetric operations
- build/dependency enrichment
- CBOM/CycloneDX import or export

### Phase 3

- AI-assisted summarization
- probable ownership inference
- work-package grouping by app/team/system
- richer executive reporting

## What the PQC Scanner Looks For

The scanner should focus on quantum-vulnerable public-key cryptography and related operational dependencies.

### Core finding categories

- `ASYMMETRIC_ALGORITHM`
  - RSA
  - DSA
  - Diffie-Hellman
  - ECDH
  - ECDSA
- `CERTIFICATE_USAGE`
  - X.509 certificate parsing
  - CSR generation
  - keystore and truststore handling
- `TLS_CONFIGURATION`
  - SSL/TLS context setup
  - trust manager / key manager configuration
  - mTLS and ingress TLS configuration
- `JWT_OR_TOKEN_SIGNING`
  - RS256
  - ES256
  - other asymmetric signing algorithms
- `SSH_USAGE`
  - SSH key handling
  - host key validation
- `CODE_SIGNING`
  - jar signing
  - package signing
  - artifact signing
- `KMS_OR_HSM_ASYMMETRIC`
  - asymmetric operations through cloud KMS or HSM APIs
- `CUSTOM_CRYPTO_WRAPPER`
  - internal abstractions that hide actual RSA/ECC calls
- `LEGACY_CRYPTO_HYGIENE`
  - MD5
  - SHA-1
  - weak key-size references

## Context Classification

Each file should be classified so the scanner can separate real migration work from architectural noise.

### File classes

- `frontend`
- `backend`
- `shared_library`
- `infrastructure_config`
- `batch_integration`
- `test`
- `docs`
- `unknown`

### Why this matters

A React or Angular file that displays certificate status or algorithm labels is very different from a Spring Boot service generating RSA keys or verifying JWT signatures.

## Reference vs Implementation

Each finding should also be tagged as:

- `implementation`
- `configuration`
- `dependency`
- `reference_only`
- `test_example`
- `documentation`

This is one of the biggest differences versus generic inventory tools. It allows the scanner to say whether code changes are likely needed.

## Migration Classes

Every finding should map to a likely PQC migration class:

- `PKI_CERTIFICATE_LIFECYCLE`
- `PROTOCOL_STACK`
- `APPLICATION_SIGNING`
- `APPLICATION_KEY_EXCHANGE`
- `DEPENDENCY_DRIVEN`
- `CUSTOM_REFACTOR`
- `LOW_RELEVANCE_REFERENCE`

These classes should drive both recommendations and effort estimates.

## Complexity Scoring

Use simple weighted heuristics rather than opaque modeling.

### Suggested inputs

- number of asymmetric findings
- number of distinct vulnerable algorithms
- number of files affected
- number of backend or integration files affected
- presence of custom wrappers
- presence of auth, token, or certificate validation logic
- spread across multiple application areas
- whether the finding is implementation, config, or reference only

### Suggested output

- `low`
  - config or cert inventory driven
  - few implementation findings
  - mostly dependency or platform migration
- `medium`
  - application signing or validation code present
  - limited direct code changes likely
- `high`
  - custom crypto logic
  - multiple services
  - authentication or protocol-heavy code paths

## Output Model

### Combined scanner model

In a combined `pii,pqc` run, each finding should include:

- `finding_domain`
  - `pii`
  - `pqc`

Each file report should include:

- `pii_summary`
- `pqc_summary`
- `overall_change_likelihood`

Keep these separate so the customer can reason about the results.

### Example file report

```json
{
  "file_path": "src/main/java/com/example/AuthService.java",
  "application_type": "backend",
  "pii_summary": {
    "total_findings": 4
  },
  "pqc_summary": {
    "total_findings": 3,
    "categories": {
      "ASYMMETRIC_ALGORITHM": 1,
      "JWT_OR_TOKEN_SIGNING": 1,
      "CERTIFICATE_USAGE": 1
    },
    "migration_complexity": "medium"
  },
  "overall_change_likelihood": "high"
}
```

## Differentiation

The intended position of this scanner is:

- `CBOM and crypto inventory tools`
  - answer what cryptography exists
- `this scanner`
  - answers what matters in application code, what likely needs to change, and how hard migration will be

That means the scanner should emphasize:

- file and line attribution
- application context classification
- reference vs implementation filtering
- migration class
- effort guidance

## Recommended Implementation Structure

```text
tools/pqc_readiness_scanner/
  app.py
  pqc_scanner/
    __init__.py
    classifier.py
    discovery.py
    models.py
    reporting.py
    rules.py
    scanner.py
    scoring.py
```

## Scaffold Delivered In This Repo

This repository now includes a Phase 1 scaffold that:

- scans source trees for PQC-relevant crypto usage
- classifies files by likely role
- emits line-level findings
- scores per-file migration complexity
- writes JSON and CSV reports

The scaffold is intentionally deterministic and lightweight so it can be integrated into the existing migration scanner without forcing AI or heavyweight dependencies.
