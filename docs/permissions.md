# Permissions & Security

## Roles
- `Real Estate Manager`
- `Property Manager`
- `Leasing Officer`
- `Real Estate Accountant`
- `Rental Cashier`
- `Sales Officer`
- `Maintenance Officer`
- `Tenant Portal User` (`desk_access = 0`)
- `Landlord Portal User` (`desk_access = 0`)

## Controls
- Company-level isolation via `permission_query_conditions` and controller validation.
- Server-side portal isolation via `Portal User` mapping on `Customer` and `Supplier`.
- Backend feature-flag validation (`require_feature`) on all module controllers and services.
