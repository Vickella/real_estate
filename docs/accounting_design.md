# Accounting Design

All financial transactions post through native ERPNext documents (`Sales Invoice`, `Payment Entry`, `Journal Entry`) with `Property` Accounting Dimension propagated to header and child rows.

## 1. Company-Owned Rental Billing & Collection

- **Billing**: `Sales Invoice` (`Dr Tenant Receivable`, `Cr Rental Income` + Taxes)
- **Collection**: `Payment Entry` (`Dr Bank / Cash`, `Cr Tenant Receivable`)

## 2. Security Deposits (Liability)

- **Collection**: `Journal Entry` (`Dr Bank / Cash`, `Cr Tenant Security Deposit Liability`)
- **Refund**: `Journal Entry` (`Dr Tenant Security Deposit Liability`, `Cr Bank / Cash`)
- **Application to Arrears**: `Journal Entry` (`Dr Tenant Security Deposit Liability`, `Cr Tenant Receivable` with `reference_type="Sales Invoice"`)

## 3. Third-Party Agency Accounting

- **Agency Rent Billing**: `Sales Invoice` (`Dr Tenant Receivable`, `Cr Landlord Funds Payable`) — never booked as company `Rental Income`.
- **Management Fee**: `Journal Entry` (`Dr Landlord Funds Payable`, `Cr Property Management Fee Income`)
- **Landlord Settlement Payout**: `Journal Entry` (`Dr Landlord Funds Payable`, `Cr Client Funds Bank Account`)

## 4. Property Sales & Development

- **Buyer Deposit / Instalment (Pre-Transfer)**: `Journal Entry` (`Dr Bank / Cash`, `Cr Customer Advance Liability`)
- **Revenue Recognition (On Transfer of Control)**: `Journal Entry` (`Dr Customer Advance Liability / Buyer Receivable`, `Cr Property Sales Revenue`; optional `Dr Property Cost of Sales`, `Cr Property Inventory`)
- **Development WIP Capitalisation**: `Journal Entry` (`Dr Property Inventory / Investment Property`, `Cr Property Development WIP`)

## 5. Property Valuation (IAS 40)

- **Indicative Market Value**: No GL posting.
- **Approved Fair Value Gain**: `Journal Entry` (`Dr Investment Property`, `Cr Property Fair Value Gain`)
- **Approved Fair Value Loss**: `Journal Entry` (`Dr Property Fair Value Loss`, `Cr Investment Property`)
