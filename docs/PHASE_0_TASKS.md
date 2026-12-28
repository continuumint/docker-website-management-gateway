# Phase 0 task slice

This repository carries the Phase 0 work that names it in [PHASE_TASKS.md](../../website_management_platform/docs/PHASE_TASKS.md) on the platform repo.

## Tasks owned by this project

| Task | Title | Owner | Depends on | Acceptance |
|---|---|---|---|---|
| T0-02 | Map memberships, roles, service principals, tenant selectors and restricted database/migration identities. | Identity / Gateway | T0-01 | P0-01/02 |
| T0-06 | Pin images, reference commit and private packages; record restore targets, CI identity and disposable resources. | Operations / release | T0-02 | P0-02/03/04 |

## Acceptance evidence

The full acceptance register lives in the [platform development plan](../../website_management_platform/blob/main/docs/DEVELOPMENT_PLAN.md#acceptance-evidence-register).

For T0-02 the acceptance is **P0-01** and **P0-02**:

- **P0-01** — Each pilot decision has a named person, date and approved value. Two synthetic tenants, distinct users, service identities, valid and invalid mappings and site fallback are specified.
  - Pass evidence: Signed scope and mapping matrix, access and rollback roster.

- **P0-02** — Schema drift and link checks exit 0. Consumer digests match pinned contracts. Valid, denied, duplicate, conflicting and pending fixtures have defined results.
  - Pass evidence: Revision manifest, check logs, fixture results, migration and restricted-role design.

For T0-06 the acceptance is **P0-02**, **P0-03**, and **P0-04**:

- **P0-02** — Schema drift and link checks exit 0. Consumer digests match pinned contracts. Valid, denied, duplicate, conflicting and pending fixtures have defined results.
  - Pass evidence: Revision manifest, check logs, fixture results, migration and restricted-role design.

- **P0-03** — Marketing accepts atomic local-only intake, C1–C5, original-key lookup, inbox, notifications and recovery responsibilities. Provider readiness, C28, CI identity and disposable target plans have owners.
  - Pass evidence: Written commitment, versioned request and receipt examples, dependency and credential-scope review.

- **P0-04** — No-training terms, model and region, retention, disclosure, consent, enabled locales, accessibility, evaluation thresholds, cost and recovery limits are approved or explicitly blocked from use. All pilot-required items must be approved.
  - Pass evidence: Signed policy versions, per-locale review, labeled evaluation set and measurable target sheet.

## Workflow state

Open, in progress, blocked, ready for review, and closed live on the [GitHub issues](https://github.com/continuumint/website_management_platform/issues/7) for T0-02 and [T0-06](https://github.com/continuumint/website_management_platform/issues/11). This file does not carry a workflow column.
