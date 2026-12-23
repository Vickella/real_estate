# Testing & Financial Reconciliation

## Running Automated Tests

```bash
bench --site <test-site> run-tests --app real_estate
```

## Test Suites
- `test_installation.py`: Roles, custom fields, Accounting Dimension, default Items.
- `test_lease_and_billing.py`: Lease lifecycle, overlap rejection, billing, duplicate prevention, GL balance & Property dimension.
- `test_payments_and_deposits.py`: Security deposit collection, refund, excess refund rejection, arrears application, Payment Entry allocation.
- `test_property_sales.py`: Stand sales, instalment rounding, advance liability, controlled revenue & cost of sale recognition.
- `test_agency_and_settlements.py`: Agency billing separation (`Landlord Funds Payable` vs `Rental Income`).
- `test_valuation_and_development.py`: IAS 40 fair value gain/loss and inventory rejection.
- `test_security_and_portals.py`: Feature-flag backend enforcement.
