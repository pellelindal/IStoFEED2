# ImageShop → FEED Integration

Python integration that synchronizes missing main images in FEED by sourcing them from ImageShop (Consilimo tenant). The solution is structured for reuse with other companies through configuration changes.

## Features
- OAuth client-credential authentication against FEED.
- Pagination across FEED export pages with `missingMainImage=true`.
- Lookup of ImageShop listing URLs per product (`https://v.imgi.no/{company}-{item}/listing`).
- Validation of ImageShop responses before triggering FEED uploads with the source URL.
- Upload to FEED media import endpoint with logging of returned GUIDs.
- Persistent `exportFrom` timestamp to avoid reprocessing on subsequent runs.
- Structured logging to console, rotating files, and JSONL audit trails.

## Project Structure
```
integration/
  config.py            # Configuration parsing and validation
  feed_client.py       # FEED API wrapper (token, export, media upload)
  imageshop_client.py  # ImageShop fetcher
  logging_setup.py     # Shared logging configuration
  runner.py            # Orchestration and metrics
  state_store.py       # Handles last-run persistence
main.py                # CLI entrypoint
config.json            # Consilimo defaults (update credentials as needed)
requirements.txt       # Python dependencies
```

## Quick Start
1. Ensure Python 3.10+ is installed.
2. Install dependencies:
   ```powershell
   python -m pip install -r requirements.txt
   ```
3. Update `config.json` if necessary (client secrets can also be provided via environment variables `FEED_CLIENT_ID` and `FEED_CLIENT_SECRET`).
4. Run the integration:
   ```powershell
   python main.py --config config.json --log-file logs/integration.log
   ```

## Runtime Artifacts
- `logs/integration.log` – execution log with high-level events.
- `state/last_run.json` – timestamp from the last successful run, used for the next `exportFrom`.
- `state/upload_guids.jsonl` – JSON lines mapping item codes to upload GUIDs and responses.
- `state/run_summary.jsonl` – JSON lines with per-run counters.

## Adapting to Other Companies
Update the following fields in `config.json` (or create a separate config file):
- `companySlug`: Used to build ImageShop URLs.
- `oauth.tokenUrl`, `oauth.clientId`, `oauth.clientSecret`: Credentials for the tenant.
- `feed.exportUrl`, `feed.mediaUploadUrl`: FEED endpoints for the tenant.
- `defaultExportFrom`: Seed timestamp used until the first successful run persists its own value.

## Operational Notes
- Each upload request references the original ImageShop URL directly.
- Failed uploads or invalid images are logged with context for follow-up.
- Re-run the script at desired cadence (e.g., scheduled task); it will only process items added since the previous run.
