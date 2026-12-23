# Installation Guide

## Prerequisites

- Frappe Framework v15
- ERPNext v15 (already installed on the target site)

## Steps

```bash
bench get-app https://github.com/Vickella/real_estate.git
bench --site <site-name> install-app real_estate
bench --site <site-name> migrate
bench --site <site-name> clear-cache
```

On installation, `real_estate.install.after_install` idempotently:
1. Registers 9 Real Estate roles.
2. Creates custom fields on `Customer` and `Project`.
3. Seeds default `Property Type` records and non-stock service `Item` records.
4. Creates the `Property` Accounting Dimension.
5. Initialises `Real Estate Settings`.
