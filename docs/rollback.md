# Rollback Procedure

1. Put site in maintenance mode: `bench --site <site> set-maintenance-mode on`.
2. Restore pre-deployment database backup: `bench --site <site> restore <backup.sql.gz>`.
3. Checkout previous release tag in `apps/real_estate`.
4. Run `bench --site <site> migrate` and `bench restart`.
5. Disable maintenance mode: `bench --site <site> set-maintenance-mode off`.
