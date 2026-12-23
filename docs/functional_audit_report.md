# VerityProperty — Functional Audit Report & Requirements Traceability Matrix (Baseline `v0.1.0`)

**Reviewed Baseline**: Commit `78778149aef9c48b5e84d8d469a838abacb9c152` (`v0.1.0`)  
**Target Platform**: Frappe Framework `15.111.1` / ERPNext `15.111.0`

## Baseline Inventory
- **DocTypes**: 15 principal DocTypes, 9 child tables (24 total DocType folders).
- **Reports**: 14 Script Reports (15th report missing vs `docs/architecture.md`).
- **Print Formats**: 6 A4 Jinja Print Formats.
- **Custom Pages**: `rental-collections`, `real-estate-calendar`.
- **Portals**: `tenant_portal`, `landlord_portal` (missing `buyer_portal`).
- **Tests**: 7 test files (9 test methods) passing on `test.local`.

## Requirements Traceability Matrix & Deficiency Classification

| ID | Area | Baseline Implementation | Identified Gap | Severity | Remediation Plan |
|---|---|---|---|---|---|
| AUD-01 | Feature Flags | Site-wide `Real Estate Settings` only | Company-specific feature flags not enforced per Company | **P0** | Add per-company business model/feature flags to `Real Estate Company Settings` + `require_feature(key, company=...)` |
| AUD-02 | Multi-Currency JE | `create_journal_entry` sums `debit_in_account_currency` | Cross-currency JEs fail company-currency balance check | **P0** | Resolve exchange rates via ERPNext and validate balance in company currency (`debit` vs `credit`) |
| AUD-03 | Sales Revenue Recognition | Manual `cost_of_sale_amount` on `recognise_revenue` | No transfer-of-control approval gate; manual COS; unverified over-time option | **P0** | Require `transfer_of_control_approved`, derive COS from `Property Unit.allocated_cost`, disable unsupported over-time option |
| AUD-04 | Development Costing | `get_project_accumulated_cost` sums all Project GL entries | Mixes non-WIP accounts; no WIP allocation DocType or unit cost tracking | **P0** | Filter WIP/capitalisable accounts, create `Development Cost Allocation` DocType, update `Property Unit.allocated_cost` |
| AUD-05 | Landlord Settlements | Queries `Sales Invoice.posting_date` and `grand_total - outstanding` | Misses partial receipts across months; allows over-payouts without lock | **P0** | Query submitted `Payment Entry Reference` allocations by receipt date, add `FOR UPDATE` lock, validate against remaining payable |
| AUD-06 | Security Deposits | `Security Deposit` has no row-level DB lock or JE cancel hook | Concurrent refunds could race; cancelled JE leaves stale deposit entry | **P0** | Add `FOR UPDATE` lock on refund/apply, validate entry rows link to submitted JE/PE, block/reverse on JE cancel |
| AUD-07 | Portal & Report Security | `permission_query_conditions` only on 2 DocTypes; Tenant portal shows all Customer invoices | Missing query conditions on 10 DocTypes; reports lack company boundary when filter omitted; no Buyer Portal | **P0** | Add `permission_query_conditions` for all RE DocTypes, enforce `get_allowed_companies_for_user` in reports, scope Tenant invoices, add Buyer Portal |
| AUD-08 | Rental Collections & Billing | KPI query capped at `LIMIT 500`; Draft vs Invoiced not separated | Portfolio KPIs truncated at 500 rows; draft invoices marked `Invoiced` | **P0** | Separate full-population KPI SQL from paginated register; add `Draft Generated` status distinct from `Invoiced` |
| AUD-09 | Property Valuation | Uses manual `previous_carrying_amount`; no policy/classification guard for Owner-Occupied/Cost Model | Allows FV posting on Cost Model or Owner-Occupied; no cancellation reversal | **P0** | Derive carrying amount from GL, restrict IAS 40 FV to `Investment Property` + `Fair Value Model`, handle `on_cancel` reversal |
| AUD-10 | Bulk Unit Creation & Lease Lifecycle | Manual unit creation; no auto-activation/expiry scheduler; charge frequency ignored on multi-month billing | Monthly charges not multiplied on quarterly leases; no auto-activate/expire | **P1** | Add `create_bulk_units`, fix charge frequency multiplier, add daily lease lifecycle transition job |
| AUD-11 | Calendar & Reminders | Event list only; reminders only cover lease expiry | Needs monthly grid view and reminders for rent due, arrears, instalments, reservations | **P1** | Upgrade `real-estate-calendar` to monthly grid + agenda, expand `notifications.py` |
| AUD-12 | Reports & Print Formats | 14 reports, 6 print formats | Missing Property Register, Buyer Advances, Dev WIP Recon, Landlord Statement, Client Bank Recon, and 6 print formats | **P2** | Add missing reports and print formats; add historical as-of ageing calculation |
