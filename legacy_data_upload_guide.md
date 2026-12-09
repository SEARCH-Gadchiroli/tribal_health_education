# Production Guide: Legacy Tribal Health Education Data Upload

This document provides step-by-step instructions to run the legacy Tribal Health Education data upload in **Production**.

---

## 1. Prerequisites in Production

Before running the upload script on your production bench:

1. **Ensure `kobo_token` is configured** in your site's `site_config.json`:
   ```json
   {
     "kobo_token": "a0a8bbe737a4dc300bf0bef691ca5beac9cefef8"
   }
   ```
   *(Or set via CLI: `bench --site <prod-site> set-config kobo_token "a0a8bbe737a4dc300bf0bef691ca5beac9cefef8"`)*

2. **Ensure Apps are Updated & Migrated**:
   ```bash
   bench --site <prod-site> migrate
   ```

3. **Data Source**:
   - Google Sheet: [Tribal Health Education Legacy Sheet](https://docs.google.com/spreadsheets/d/1yQzzaJ-0OtPX0nutXDM4vw6Z2xQTFO0NlOXm-lmRcaQ/edit?gid=1604786624#gid=1604786624)
   - Export URL: `https://docs.google.com/spreadsheets/d/1yQzzaJ-0OtPX0nutXDM4vw6Z2xQTFO0NlOXm-lmRcaQ/export?format=csv&gid=1604786624`

---

## 2. Step-by-Step Execution

### Step 1: Run Dry-Run Validation (Recommended)
Run a dry-run first to verify connection to the Google Sheet and schema parsing without inserting records:

```bash
bench --site <prod-site> execute tribal_health.legacy_import.import_legacy_data --kwargs "{'dry_run': True}"
```

**Expected output:**
```
Starting Legacy Tribal Health Education Import (dry_run=True, download_photos=True, limit=None)...
Total rows fetched from Google Sheet: 380
...
--- IMPORT SUMMARY ---
Total Rows: 380
Raw Records Created: 380
Village Health Education Records Created: 380
Errors: 0
----------------------
```

---

### Step 2: Run Full Production Import
Execute the full upload pipeline with automatic photo downloading:

```bash
bench --site <prod-site> execute tribal_health.legacy_import.import_legacy_data --kwargs "{'dry_run': False, 'download_photos': True}"
```

> [!TIP]
> - If running on a remote server over SSH, you can run inside a `tmux` or `screen` session, or launch with `nohup`:
>   ```bash
>   nohup bench --site <prod-site> execute tribal_health.legacy_import.import_legacy_data --kwargs "{'dry_run': False, 'download_photos': True}" > import.log 2>&1 &
>   ```
> - Monitor progress in real time with: `tail -f import.log`

---

### Step 3: Verify the Import
Run the verification command to confirm total record counts and inspect sample docs:

```bash
bench --site <prod-site> execute tribal_health.verify_import.verify_import
```

**Expected verification output:**
```
=== DATABASE VERIFICATION ===
Total Village Health Education records: 380+
Total Raw Village Health Education records: 380+
Total Topic entries (Child table): 1000+
Total Location entries (Child table): 380+
Total Photos attached & managed: 340+
==============================
```

---

## 3. Key Pipeline Features

1. **Idempotency & Deduplication**:
   - Each record embeds its Kobo Submission ID in `gps_raw` (e.g. `[Kobo ID: 529813374]`).
   - If the script is re-run, existing records are automatically skipped to prevent duplicates.

2. **Village Resolution**:
   - Uses `referral.api.resolve_village()` to match Marathi/Devanagari village names against production `tabVillage Profile`.
   - The raw village text is always preserved in `Raw Village Health Education`.

3. **Multi-Topic Parsing**:
   - Extracts all covered topics and creates corresponding rows in the `topics` child table (`Village Health Education Topic`) mapped to standardized English labels (`Mosquito Net Usage`, `Scabies`, `Back Pain / LUMBAGO`, `Heat Stroke`, `Water Purification`, `Ringworm`, `Diarrhea`, `BP`, `Paralysis`, `Jaipur Foot Camp`).

4. **Multi-Location & Media Attachment**:
   - Creates rows in the `locations` child table (`Village Health Education Location`) for each location with participant counts.
   - Downloads photos from Kobo's media API using `kobo_token` and saves them in Frappe File Manager as public attachments (`Home/Attachments`).

---

## 4. Script Files Reference

| Script Path | Purpose |
| :--- | :--- |
| `apps/tribal_health/tribal_health/legacy_import.py` | Main import pipeline (`import_legacy_data`) |
| `apps/tribal_health/tribal_health/verify_import.py` | Verification and summary script (`verify_import`) |
| `apps/tribal_health/tribal_health/inspect_villages.py` | Village resolution diagnostic tool (`inspect_unresolved_villages`) |


Quick Production Commands:
Dry-Run Validation (Verifies connectivity and schema without writing):

bash
bench --site <prod-site> execute tribal_health.legacy_import.import_legacy_data --kwargs "{'dry_run': True}"
Full Production Upload (With automatic photo downloading & attachment):

bash
bench --site <prod-site> execute tribal_health.legacy_import.import_legacy_data --kwargs "{'dry_run': False, 'download_photos': True}"
Verify Upload:

bash
bench --site <prod-site> execute tribal_health.verify_import.verify_import
