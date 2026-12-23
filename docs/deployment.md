# Deployment Guide

1. Back up database and site files: `bench --site <site> backup --with-files`.
2. Pull verified release tag/commit on `main`.
3. Run `bench --site <site> migrate` and `bench build --app real_estate`.
4. Restart bench workers (`bench restart` or supervisorctl).
5. Verify `Real Estate Settings` and `Real Estate Company Settings` before enabling `Automated Billing` or `Automated Reminders`.
