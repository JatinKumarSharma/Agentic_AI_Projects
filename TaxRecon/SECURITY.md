# Security policy

TaxRecon handles GST returns and purchase data: treat it as confidential.

## Reporting a vulnerability

This project is pre-release. Report issues privately to the maintainer
(GitHub security advisory on this repository, or the contact on the portfolio
site). Do not open a public issue with exploit details.

## Ground rules

- Client data (GSTINs, invoice numbers, amounts, snapshots) never leaves the
  organisation's workspace in the self-host edition; in the hosted demo it is
  stored encrypted-at-rest in the demo database and never logged.
- Secrets live in environment variables or the Vault, never in the repo; the
  JSON log pipeline redacts secret-looking keys, and tests pin that behaviour.
- The LLM layer is untrusted: its output is schema- and evidence-validated,
  and it never performs matching or tax arithmetic (docs/02-architecture.md).
- Dependencies are pinned; CI runs scans (Trivy on the image) before release.

## Supported versions

Pre-alpha: only the latest `main` is supported.
