# YGG — Phase 1

Booking snapshot imports and reconciliation for YTD hotel booking workbooks. Phase 1 deliberately contains no AI agents, local LLMs, LiteLLM, BI dashboards, promotions, search integrations, or background-worker infrastructure.

## Stack

- **Backend:** Python 3.12, FastAPI, SQLAlchemy, pandas, openpyxl
- **Frontend:** Next.js, React, TypeScript
- **Database:** PostgreSQL 16 with the pgvector extension prepared for later phases
- **Infrastructure:** Docker Compose with only PostgreSQL, backend, and frontend
- **Authentication:** administrator HTTP Basic authentication configured through environment variables

Imports run synchronously. Redis and a separate worker service are intentionally omitted in Phase 1.

## VPS setup

No Python, Node.js, or database dependencies need to be installed on the host other than Docker and the Docker Compose plugin.

1. Clone the repository and switch to `develop`:

   ```bash
   git clone https://github.com/aipilotlab/YGG.git
   cd YGG
   git checkout develop
   ```

2. Create the local environment file:

   ```bash
   cp .env.example .env
   ```

3. Edit `.env`. Replace `CHANGE_ME_DATABASE_PASSWORD` and `CHANGE_ME_ADMIN_PASSWORD` with independent strong secrets. The password embedded in `DATABASE_URL` must match `POSTGRES_PASSWORD`; URL-encode reserved characters if necessary. Never commit `.env`.

4. Build and start the application:

   ```bash
   docker compose up -d --build
   docker compose ps
   ```

   The backend container runs the Alembic migration before starting FastAPI. PostgreSQL data and original uploaded workbooks are stored in separate named Docker volumes.

5. Open:

   - Frontend: `http://VPS_HOST:3000`
   - API documentation: `http://VPS_HOST:8000/docs`
   - Health check: `http://VPS_HOST:8000/api/health`

For an internet-facing deployment, put the frontend and backend behind HTTPS and restrict direct database/network access. PostgreSQL is not exposed on a host port by this Compose file.

## Workbook contract

Only `.xlsx` and `.xlsm` files are accepted. The first worksheet must contain exactly the following 29 headers. Missing, unexpected, empty, or duplicate headers reject the import loudly.

| Source header | Normalized field |
|---|---|
| Agencies Country | `agency_country` |
| AgencyID | `agency_id` |
| Agency | `agency_name` |
| CreateDate | `create_date` |
| Status | `status` |
| EndSupplierGroupName | `supplier_group` |
| Company | `company` |
| Business Nature Group | `business_nature` |
| BookingsID | `bookings_id` |
| Supplier | `supplier` |
| Agency City | `agency_city` |
| SalesManager | `sales_manager` |
| Pax Nationality | `nationality` |
| EndSupplierClassification | `supplier_classification` |
| Hotel_Country | `hotel_country` |
| Hotel City | `hotel_city` |
| Hotel ID | `hotel_id` |
| Hotel Name | `hotel_name` |
| Stars | `stars` |
| Previous Turnover | `prev_turnover` |
| Current Turnover | `curr_turnover` |
| Previous Revenue | `prev_revenue` |
| Current Revenue | `curr_revenue` |
| Previous % CXL | `prev_cxl_pct` |
| Current % CXL | `curr_cxl_pct` |
| Previous RoomNight | `prev_room_nights` |
| Current RoomNight | `curr_room_nights` |
| Previous MU | `prev_mu` |
| Current MU | `curr_mu` |

Financial parsing supports decimal comma/dot, currency symbols, grouped thousands, parentheses, and trailing minus signs. Numeric values use `Decimal`, not binary floating-point arithmetic. Dates support Excel serials, ISO values, and day-first strings. Unparseable required values are reported as row errors rather than silently coerced.

## Snapshot and reconciliation rules

1. **Original files are immutable.** Each accepted upload receives a UUID filename on the upload volume, a SHA-256 hash, an import batch ID, an uploader, and an upload timestamp.
2. **Exact re-uploads are rejected.** A repeated SHA-256 returns HTTP `409` with the original batch ID. No second batch or second stored file is created.
3. **Raw rows are preserved.** For structurally valid workbooks, every source row is stored as JSON with its original headers, Excel row number, validation issues, and duplicate flag. Structurally invalid uploads retain the original file and a failed batch report.
4. **Duplicates never inflate totals.** When `BookingsID` occurs more than once in one file, all raw rows remain, the first occurrence is used, and later occurrences are excluded from snapshots and financial totals. The quality report lists every duplicated ID and its count.
5. **Booking counts are deduplicated.** `distinct_booking_ids` counts unique accepted `BookingsID` values only. Repeated snapshots add history but do not create another keyed booking.
6. **Missing IDs stay separate.** Rows without `BookingsID` are retained and flagged. They are not counted as keyed bookings and are never matched to a keyed booking or to another unkeyed row using unreliable heuristics.
7. **Negative revenue is valid.** Negative values are preserved and included in totals, with an informational quality issue.
8. **History is append-only.** Every accepted row creates an immutable snapshot, including unchanged rows. The current `bookings` row is a projection; `booking_snapshots` is the historical record.
9. **Changes are explicit.** Status changes and changes to turnover, revenue, cancellation percentage, room nights, or MU create `booking_changes` records with old and new values.
10. **Disappeared is not lost.** A booking absent from a later snapshot is never automatically classified as lost. Disappearance checks run only when there are no row errors and the new file covers the previous successful YTD date range. By default, two consecutive validated absences raise `POTENTIALLY_DISAPPEARED`; reappearance clears the flag and adds a change event.
11. **Errors constrain reconciliation.** Rows with required date/status/financial parsing errors remain in raw storage but do not update the current booking projection. Any such row disables disappearance classification for that import.

A batch ends as `COMPLETE`, `COMPLETE_WITH_ERRORS`, or `FAILED`. Every completed import includes a quality report with row counts, unique IDs, missing IDs, duplicates, issue counts, coverage dates, reconciled totals, change counts, and disappearance-validation status.

## API

All import endpoints require the configured administrator credentials.

```bash
# List import batches
curl -u 'admin:YOUR_ADMIN_PASSWORD' http://VPS_HOST:8000/api/imports

# Upload and process a workbook
curl -u 'admin:YOUR_ADMIN_PASSWORD' \
  -F 'file=@/secure/path/snapshot.xlsx' \
  http://VPS_HOST:8000/api/imports

# Inspect one batch
curl -u 'admin:YOUR_ADMIN_PASSWORD' \
  http://VPS_HOST:8000/api/imports/BATCH_UUID
```

The upload limit defaults to 50 MB and can be changed with `MAX_UPLOAD_MB`. The disappearance threshold defaults to 2 and can be changed with `DISAPPEARANCE_THRESHOLD`.

## Data model

- `import_batches`: original file metadata, SHA-256, status, counts, coverage, and quality report
- `import_raw_rows`: original row values and validation outcomes
- `bookings`: current normalized projection, keyed by `BookingsID` where present
- `booking_snapshots`: immutable normalized values for every accepted row in every batch
- `booking_changes`: status, financial, disappearance, and reappearance events
- `audit_logs`: upload, login, import completion, and import failure events

## GitHub Actions verification

`.github/workflows/ci.yml` runs on pushes and pull requests to `develop`, `main`, or `master`:

- backend tests against a real PostgreSQL 16/pgvector service, including an Alembic migration check
- frontend TypeScript checking and a Next.js production build
- Docker Compose configuration validation and backend/frontend image builds

The tests generate synthetic workbooks in temporary directories. No source Excel files, secrets, production data, or local environment files are required or committed.

## Operational notes

Back up both `postgres_data` and `upload_data`; the database alone is not a complete backup because original workbooks live on the upload volume. Do not manually edit or delete stored originals. The repository `.gitignore` excludes Excel files, uploads, environment files, private keys, local databases, and dependency directories.
