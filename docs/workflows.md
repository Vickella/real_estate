# Business Workflows

## Lease Lifecycle
`Draft` -> `Submitted` (`Scheduled` if future start date, else `Active`) -> `Expiring` -> `Renewed` / `Terminated` / `Expired` / `Cancelled`.

## Property Sale Lifecycle
`Draft` -> `Reserved` (optional, auto-expires if unsubmitted) -> `Agreement Approved` (Submitted) -> `Payment in Progress` -> `Fully Settled` -> `Transfer in Progress` -> `Completed` (`Property Unit.unit_status = Sold`).

## Landlord Settlement Lifecycle
`Draft` -> `Fetch Unsettled Transactions` -> `Submitted` (`Approved`) -> `Post Fees & Payout` (`Partially Settled` / `Settled`).
