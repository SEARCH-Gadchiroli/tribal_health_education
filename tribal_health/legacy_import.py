import frappe
from frappe import _
import requests
import csv
import io
import re
import os
from datetime import datetime
from frappe.utils.file_manager import save_file
from referral.api import resolve_village, transliterate_to_roman, translate_to_english

GOOGLE_SHEET_CSV_URL = (
    "https://docs.google.com/spreadsheets/d/1yQzzaJ-0OtPX0nutXDM4vw6Z2xQTFO0NlOXm-lmRcaQ/export?format=csv&gid=1604786624"
)

TOPICS_MAP_EN = {
    "मच्‍छरदाणीचा वापर": "Mosquito Net Usage",
    "मच्छरदाणीचा वापर": "Mosquito Net Usage",
    "मच्छरदाणी": "Mosquito Net Usage",
    "मच्‍छरदाणी": "Mosquito Net Usage",
    "खरूज": "Scabies",
    "खरुज": "Scabies",
    "पाठ कंबरदुखी": "Back Pain / LUMBAGO",
    "पाठ- कंबरदुखी": "Back Pain / LUMBAGO",
    "कंबरदुखी": "Back Pain / LUMBAGO",
    "उष्‍माघात": "Heat Stroke",
    "उष्माघात": "Heat Stroke",
    "पाण्‍याचे शुध्‍दीकरण": "Water Purification",
    "पाण्याचे शुद्धीकरण": "Water Purification",
    "पाण्याचे शुध्दीकरण": "Water Purification",
    "गजकर्ण": "Ringworm",
    "हगवण": "Diarrhea",
    "डायरिया": "Diarrhea",
    "बीपी": "BP",
    "लकवा": "Paralysis",
    "जयपुर फुट कॅम्प": "Jaipur Foot Camp",
    "जयपुर": "Jaipur Foot Camp",
    "जयपूर": "Jaipur Foot Camp",
}

AREA_MAP = {
    "कारवाफा": "Karwafa",
    "पेंढरी": "Pendhari",
    "धानोरा": "Dhanora",
    "रांगी": "Rangi",
    "मुरूमगाव": "Murumgao",
    "1": "Karwafa",
    "2": "Pendhari",
    "3": "Dhanora",
    "4": "Rangi",
    "5": "Murumgao"
}

def clean_text(val):
    if not val:
        return ""
    # Remove zero-width joiners/spaces and strip
    val = str(val).replace("\u200d", "").replace("\u200c", "").replace("\ufeff", "").strip()
    return val

def parse_date(date_str):
    date_str = clean_text(date_str)
    if not date_str:
        return None
    # Handle formats: M/D/YYYY, YYYY-MM-DD, D-M-YYYY
    for fmt in ("%m/%d/%Y", "%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%Y/%m/%d"):
        try:
            return datetime.strptime(date_str.split(" ")[0].split("T")[0], fmt).strftime("%Y-%m-%d")
        except ValueError:
            pass
    return None

def clean_village_name(raw_village):
    v = clean_text(raw_village)
    if not v:
        return ""
    # Strip market info like '(बाजार, सोम)', '(बाजार, शुक्र)', etc.
    v = re.sub(r"\(.*?\)", "", v).strip()
    # Strip plus signs or aliases if present
    if "+" in v:
        v = v.split("+")[0].strip()
    return v

def extract_topics(row):
    found_topics = []
    # 1. Check binary indicator columns
    binary_topic_cols = [
        ("Use of Mosquito Net", "Mosquito Net Usage"),
        ("Scabies", "Scabies"),
        ("Back / Lower Back Pain", "Back Pain / LUMBAGO"),
        ("Heat Stroke", "Heat Stroke"),
        ("Water Purification", "Water Purification"),
        ("Ringworm", "Ringworm"),
        ("Diarrhea", "Diarrhea"),
        ("BP", "BP"),
        ("Paralysis", "Paralysis"),
        ("Jaipur Foot Camp", "Jaipur Foot Camp"),
    ]
    for key_pattern, en_label in binary_topic_cols:
        for col_name, col_val in row.items():
            if key_pattern.lower() in col_name.lower() and col_val == "1":
                if en_label not in found_topics:
                    found_topics.append(en_label)

    # 2. Parse raw text strings
    text_topic_cols = [
        "Select the health education topics (you can choose more than one).",
        "Select the health education topics (you can choose more than one)1.",
        "Health Education"
    ]
    for col in text_topic_cols:
        raw_val = clean_text(row.get(col, ""))
        if not raw_val:
            continue
        for marathi_sub, en_topic in TOPICS_MAP_EN.items():
            if marathi_sub in raw_val:
                if en_topic not in found_topics:
                    found_topics.append(en_topic)

    return found_topics

def download_and_save_photo(photo_url, filename, parent_dt, parent_dn):
    if not photo_url:
        return None
    token = frappe.conf.get("kobo_token") or frappe.conf.get("kobo_api_token")
    headers = {}
    if token:
        headers["Authorization"] = f"Token {token}"
    
    try:
        r = requests.get(photo_url, headers=headers, timeout=20)
        if r.status_code == 200 and r.content:
            fname = filename or "photo.jpg"
            if not fname.lower().endswith((".jpg", ".jpeg", ".png")):
                fname += ".jpg"
            file_doc = save_file(
                fname=fname,
                content=r.content,
                dt=parent_dt,
                dn=parent_dn,
                folder="Home/Attachments",
                is_private=0
            )
            return file_doc.file_url
        else:
            frappe.logger("tribal_health").warning(
                f"Failed downloading photo {photo_url}, status code: {r.status_code}"
            )
            return photo_url
    except Exception as e:
        frappe.logger("tribal_health").error(f"Error downloading photo {photo_url}: {e}")
        return photo_url

def import_legacy_data(dry_run=False, download_photos=True, limit=None):
    """
    Imports legacy tribal health education data from Google Sheet into:
    1. Raw Village Health Education
    2. Village Health Education
    """
    print(f"Starting Legacy Tribal Health Education Import (dry_run={dry_run}, download_photos={download_photos}, limit={limit})...")
    
    r = requests.get(GOOGLE_SHEET_CSV_URL, timeout=30)
    if r.status_code != 200:
        print(f"Error fetching Google Sheet CSV: HTTP {r.status_code}")
        return
    
    content = r.content.decode("utf-8", errors="replace")
    reader = csv.DictReader(io.StringIO(content))
    rows = list(reader)
    print(f"Total rows fetched from Google Sheet: {len(rows)}")

    if limit:
        rows = rows[:int(limit)]

    stats = {
        "total": len(rows),
        "created_raw": 0,
        "created_vhe": 0,
        "skipped_existing": 0,
        "resolved_villages": 0,
        "unresolved_villages": 0,
        "photos_downloaded": 0,
        "errors": []
    }

    for idx, row in enumerate(rows, 1):
        try:
            kobo_id = clean_text(row.get("_id", ""))
            kobo_uuid = clean_text(row.get("_uuid", ""))
            
            # 1. Date
            raw_date = row.get("Date") or row.get("start") or row.get("_submission_time")
            parsed_date = parse_date(raw_date)
            if not parsed_date:
                parsed_date = frappe.utils.today()

            # 2. Area
            raw_area = clean_text(row.get("Area", ""))
            area_en = AREA_MAP.get(raw_area) or transliterate_to_roman(raw_area)

            # 3. Village
            raw_village = (
                clean_text(row.get("Villages in Karwafa Area"))
                or clean_text(row.get("Villages in Pendhari Area"))
                or clean_text(row.get("Villages in Dhanora Area"))
                or clean_text(row.get("Villages in Dhanora Area_1"))
                or clean_text(row.get("Villages in Rangi Area"))
                or clean_text(row.get("Villages in Rangi Area_1"))
                or clean_text(row.get("Villages in Murumgao Area"))
                or clean_text(row.get("Villages in Murumgao Area_1"))
            )
            cleaned_vname = clean_village_name(raw_village)
            resolved_v = resolve_village(cleaned_vname) if cleaned_vname else None
            
            if resolved_v:
                stats["resolved_villages"] += 1
            else:
                stats["unresolved_villages"] += 1

            # Deduplication check: check if already exists by kobo_id or (date + village + search_driver)
            existing_vhe = None
            if kobo_id:
                existing_vhe = frappe.db.get_value(
                    "Village Health Education",
                    {"gps_raw": ["like", f"%{kobo_id}%"]},
                    "name"
                )
            
            if not existing_vhe and resolved_v and parsed_date:
                existing_vhe = frappe.db.get_value(
                    "Village Health Education",
                    {"date": parsed_date, "village": resolved_v, "search_driver_name": driver_name},
                    "name"
                )

            if existing_vhe:
                stats["skipped_existing"] += 1
                if idx % 20 == 0:
                    print(f"[{idx}/{len(rows)}] Skipped existing: {existing_vhe}")
                continue

            # 4. Session Conducted
            raw_conducted = clean_text(row.get("Was Health Education Session Conducted?", ""))
            session_conducted = "Yes" if "हो" in raw_conducted or raw_conducted == "1" else "No"
            
            raw_reason = clean_text(row.get("Reason for Not Conducting Session") or row.get("Reason for Not Conducting Session_1"))
            reason_not_conducted = translate_to_english(raw_reason) if raw_reason else ""

            # 5. GPS
            gps_raw = clean_text(row.get("Village (GPS)", ""))
            lat_str = clean_text(row.get("Village Latitude", ""))
            lon_str = clean_text(row.get("Village Longitude", ""))
            latitude, longitude = None, None
            if lat_str and lon_str:
                try:
                    latitude = float(lat_str)
                    longitude = float(lon_str)
                except ValueError:
                    pass
            elif gps_raw:
                parts = gps_raw.split()
                if len(parts) >= 2:
                    try:
                        latitude = float(parts[0])
                        longitude = float(parts[1])
                    except ValueError:
                        pass

            # 6. Staff & Patil
            driver_name_raw = clean_text(row.get("SEARCH Driver Name") or row.get("SEARCH Driver Name_1"))
            educator_name_raw = clean_text(row.get("Name of Health Educator") or row.get("Name of Health Educator_1"))
            driver_name = transliterate_to_roman(driver_name_raw) if driver_name_raw else ""
            educator_name = transliterate_to_roman(educator_name_raw) if educator_name_raw else ""

            raw_patil = clean_text(row.get("Was Health Worker Present?") or row.get("Was Health Worker Present?_1"))
            patil_met = "Yes" if "हो" in raw_patil or raw_patil == "1" else "No"

            # 7. Topics
            topics_list = [{"topic": t} for t in extract_topics(row)]
            raw_topics_str = clean_text(row.get("Select the health education topics (you can choose more than one).", ""))

            # 8. Locations
            num_places_raw = clean_text(row.get("In how many places was health education conducted?") or row.get("In how many places was health education conducted?_1"))
            try:
                num_places = int(float(num_places_raw)) if num_places_raw else 1
            except ValueError:
                num_places = 1

            total_participants_raw = clean_text(row.get("Total Number of Participants") or row.get("Total Number of Participants_1"))
            try:
                total_participants = int(float(total_participants_raw)) if total_participants_raw else 0
            except ValueError:
                total_participants = 0

            # Build Raw Doc fields
            raw_doc_fields = {
                "doctype": "Raw Village Health Education",
                "date": parsed_date,
                "select_vhe_topics": raw_topics_str,
                "area": raw_area,
                "villages_in_karwafa_area": clean_text(row.get("Villages in Karwafa Area")),
                "villages_in_pendhari_area": clean_text(row.get("Villages in Pendhari Area")),
                "villages_in_dhanora_area": clean_text(row.get("Villages in Dhanora Area") or row.get("Villages in Dhanora Area_1")),
                "villages_in_rangi_area": clean_text(row.get("Villages in Rangi Area") or row.get("Villages in Rangi Area_1")),
                "villages_in_murumgao_area": clean_text(row.get("Villages in Murumgao Area") or row.get("Villages in Murumgao Area_1")),
                "gps_location": gps_raw,
                "was_village_health_education_session_conducted_": raw_conducted,
                "reason_for_not_conducting_session": raw_reason,
                "in_how_many_places_was_village_health_education_conducted_": num_places,
                "total_number_of_participants": total_participants,
                "village_patil_met": raw_patil,
                "search_driver_name": driver_name_raw,
                "health_educator_name": educator_name_raw,
            }

            for loc_i in range(1, 5):
                loc_suffix = f"_{loc_i}" if loc_i > 1 else ""
                loc_name = clean_text(row.get(f"Location {loc_i} – Name") or row.get(f"Location {loc_i} – Name1"))
                loc_parts = clean_text(row.get(f"Location {loc_i} – Number of Participants") or row.get(f"Location {loc_i} – Number of Participants1"))
                loc_photo = clean_text(row.get(f"Location {loc_i} – Photo") or row.get(f"Location {loc_i} – Photo1"))
                loc_photo_url = clean_text(row.get(f"Location {loc_i} – Photo URL") or row.get(f"Location {loc_i} – Photo URL1"))
                
                raw_doc_fields[f"location_{loc_i}_name"] = loc_name
                try:
                    raw_doc_fields[f"location_{loc_i}_number_of_participants"] = int(float(loc_parts)) if loc_parts else 0
                except ValueError:
                    raw_doc_fields[f"location_{loc_i}_number_of_participants"] = 0
                raw_doc_fields[f"location_{loc_i}_photo"] = loc_photo_url or loc_photo

            if dry_run:
                stats["created_raw"] += 1
                stats["created_vhe"] += 1
                if idx % 50 == 0:
                    print(f"[{idx}/{len(rows)}] Dry-run parsed row successfully. Date: {parsed_date}, Village: {resolved_v or cleaned_vname}, Topics: {len(topics_list)}")
                continue

            # 1. Insert Raw Doc
            raw_doc = frappe.get_doc(raw_doc_fields)
            raw_doc.insert(ignore_permissions=True)
            stats["created_raw"] += 1

            # 2. Build Locations list for clean Doc
            locations_list = []
            for loc_i in range(1, 5):
                loc_name = clean_text(row.get(f"Location {loc_i} – Name") or row.get(f"Location {loc_i} – Name1"))
                loc_parts_str = clean_text(row.get(f"Location {loc_i} – Number of Participants") or row.get(f"Location {loc_i} – Number of Participants1"))
                loc_photo_filename = clean_text(row.get(f"Location {loc_i} – Photo") or row.get(f"Location {loc_i} – Photo1"))
                loc_photo_url = clean_text(row.get(f"Location {loc_i} – Photo URL") or row.get(f"Location {loc_i} – Photo URL1"))

                try:
                    loc_parts = int(float(loc_parts_str)) if loc_parts_str else 0
                except ValueError:
                    loc_parts = 0

                final_photo_val = loc_photo_url
                if download_photos and loc_photo_url:
                    saved_url = download_and_save_photo(
                        loc_photo_url, loc_photo_filename, "Village Health Education", raw_doc.name
                    )
                    if saved_url:
                        final_photo_val = saved_url
                        stats["photos_downloaded"] += 1

                if loc_name or loc_parts or final_photo_val:
                    locations_list.append({
                        "location_name": transliterate_to_roman(loc_name) if loc_name else f"Location {loc_i}",
                        "number_of_participants": loc_parts,
                        "photo": final_photo_val
                    })

            if total_participants == 0 and locations_list:
                total_participants = sum(l.get("number_of_participants", 0) for l in locations_list)

            # 3. Create Organized Village Health Education
            vhe_doc = frappe.get_doc({
                "doctype": "Village Health Education",
                "date": parsed_date,
                "village": resolved_v,
                "area": area_en,
                "session_conducted": session_conducted,
                "reason_for_not_conducting": reason_not_conducted,
                "number_of_places": num_places,
                "total_number_of_participants": total_participants,
                "latitude": latitude,
                "longitude": longitude,
                "gps_raw": f"{gps_raw} [Kobo ID: {kobo_id}]" if (gps_raw and kobo_id) else (gps_raw or (f"[Kobo ID: {kobo_id}]" if kobo_id else "")),
                "village_patil_met": patil_met,
                "search_driver_name": driver_name,
                "health_educator_name": educator_name,
                "raw_village_health_education": raw_doc.name,
                "topics": topics_list,
                "locations": locations_list
            })
            vhe_doc.insert(ignore_permissions=True)
            stats["created_vhe"] += 1

            if idx % 20 == 0:
                frappe.db.commit()
                print(f"[{idx}/{len(rows)}] Imported: Raw {raw_doc.name} -> Clean {vhe_doc.name} (Village: {resolved_v or cleaned_vname})")

        except Exception as e:
            err_msg = f"Row {idx} Error: {str(e)}"
            frappe.logger("tribal_health").error(err_msg)
            stats["errors"].append(err_msg)
            print(err_msg)

    if not dry_run:
        frappe.db.commit()

    print("\n--- IMPORT SUMMARY ---")
    print(f"Total Rows: {stats['total']}")
    print(f"Raw Records Created: {stats['created_raw']}")
    print(f"Village Health Education Records Created: {stats['created_vhe']}")
    print(f"Skipped Existing: {stats['skipped_existing']}")
    print(f"Resolved Villages: {stats['resolved_villages']}")
    print(f"Unresolved Villages: {stats['unresolved_villages']}")
    print(f"Photos Downloaded: {stats['photos_downloaded']}")
    print(f"Errors: {len(stats['errors'])}")
    if stats["errors"][:5]:
        print("Sample errors:", stats["errors"][:5])
    print("----------------------")
    return stats
