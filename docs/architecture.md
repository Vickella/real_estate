# Architecture

## Design Principles

- **Native ERPNext First**: Reuses `Customer`, `Supplier`, `Contact`, `Address`, `Sales Invoice`, `Purchase Invoice`, `Payment Entry`, `Journal Entry`, `Item`, `Asset`, `Project`, `Cost Center`, and `Accounting Dimension`.
- **No Independent Accounting Engine**: Never inserts, updates, or deletes `GL Entry` or `Payment Ledger Entry` directly. All financial postings use validated ERPNext documents.
- **Service Layer Separation**: Domain logic lives in `real_estate/services/`, API endpoints in `real_estate/api/`, and document controllers remain thin.
- **Strict Multi-Company & Feature Isolation**: Every transaction validates `company` ownership and backend feature flags (`Real Estate Settings`).

## Package Structure

- `real_estate/services/`: `settings.py`, `accounting.py`, `billing.py`, `collections.py`, `deposits.py`, `property_sales.py`, `development.py`, `landlord_settlement.py`, `utilities.py`, `valuations.py`, `notifications.py`
- `real_estate/api/`: `collections.py`, `calendar.py`, `portal.py`, `onboarding.py`, `integrations.py`
- `real_estate/real_estate/doctype/`: Core DocTypes and child tables
- `real_estate/real_estate/page/`: `rental-collections`, `real-estate-calendar`
- `real_estate/real_estate/report/`: 15 Script Reports
- `real_estate/real_estate/print_format/`: Company-letterhead A4 Print Formats
- `real_estate/www/`: `tenant_portal`, `landlord_portal`
