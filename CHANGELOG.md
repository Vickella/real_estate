# Changelog

## [0.2.0] - 2026-12-23

### Added & Enhanced
- Per-company business model & feature flags in `Real Estate Company Settings` enforced server-side across controllers, services, and schedulers.
- Multi-currency Journal Entry validation in company currency via ERPNext exchange rates (`services/accounting.py`).
- `Development Cost Allocation` DocType & `Development WIP Reconciliation` report; WIP queries restricted to `property_development_wip_account` with `Property Unit.allocated_cost` tracking.
- Transfer-of-control approval gate and automatic inventory cost derivation in `services/property_sales.py`; disabled unsupported over-time revenue recognition option.
- Receipt-allocation-based `Landlord Settlement` (`Payment Entry Reference` by posting date), `FOR UPDATE` payout locking, and multi-payout reference tracking.
- `Security Deposit` `FOR UPDATE` concurrency locks and `Journal Entry.on_cancel` reversal hook.
- `permission_query_conditions` extended to 14 Real Estate DocTypes; company-level boundary checks in Script Reports; scoped Tenant Portal invoices; added `Buyer Portal` (`/buyer_portal`) and `Buyer Portal User`, `Development Manager`, `Internal Auditor` roles.
- Uncapped full-population KPI queries + paginated register in `rental-collections`; `Draft Generated` vs `Invoiced` billing statuses; charge frequency scaling; daily lease auto-activation/expiry job.
- Bulk Unit/Stand creation (`Property.create_bulk_units`), 7-column Monthly Calendar Grid, expanded automated reminders, 5 new Script Reports (19 total), 4 new A4 Print Formats (10 total), and GitHub Actions CI workflow.

## [0.1.0] - 2026-12-23

### Added
- Initial production release of **VerityProperty** (`real_estate`) for Frappe & ERPNext v15.
- Core masters: `Real Estate Settings`, `Real Estate Company Settings`, `Property Type`, `Property`, `Property Unit`.
- Leasing & billing: `Lease Agreement`, `Lease Unit`, `Lease Charge`, `Lease Escalation Rule`, `Lease Billing Schedule`, automated billing engine with `FOR UPDATE` concurrency & duplicate prevention.
- Collections & deposits: `rental-collections` Desk page, native `Payment Entry` receipt processing, `Security Deposit` lifecycle with liability accounting.
- Operations: `Property Inspection`, `Property Maintenance`, `Utility Meter`, `Meter Reading`, `real-estate-calendar` Desk page, automated reminders.
- Sales & development: `Property Sale Agreement`, `Property Sale Instalment`, reservation expiry automation, `Project` development costing & WIP allocation.
- Agency & valuation: `Property Management Agreement`, `Landlord Settlement`, `Property Valuation` (IAS 40 fair value vs cost model).
- Portals, Workspace (`VerityProperty`), 15 Script Reports, 6 A4 Print Formats, integration & financial reconciliation test suite.
