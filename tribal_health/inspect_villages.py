import frappe
import csv
import io
import requests
from referral.api import resolve_village, transliterate_to_roman
from tribal_health.legacy_import import GOOGLE_SHEET_CSV_URL, clean_text, clean_village_name

def inspect_unresolved_villages():
    r = requests.get(GOOGLE_SHEET_CSV_URL, timeout=30)
    lines = r.content.decode("utf-8", errors="replace")
    reader = csv.DictReader(io.StringIO(lines))
    
    unresolved = {}
    all_vps = frappe.get_all("Village Profile", fields=["name", "village_name", "village_name_marathi", "taluka"])
    vp_names = {v.village_name.lower(): v.name for v in all_vps if v.village_name}
    vp_marathi = {v.village_name_marathi.strip(): v.name for v in all_vps if v.village_name_marathi}
    
    for r in reader:
        raw_village = (
            clean_text(r.get("Villages in Karwafa Area"))
            or clean_text(r.get("Villages in Pendhari Area"))
            or clean_text(r.get("Villages in Dhanora Area"))
            or clean_text(r.get("Villages in Dhanora Area_1"))
            or clean_text(r.get("Villages in Rangi Area"))
            or clean_text(r.get("Villages in Rangi Area_1"))
            or clean_text(r.get("Villages in Murumgao Area"))
            or clean_text(r.get("Villages in Murumgao Area_1"))
        )
        cleaned = clean_village_name(raw_village)
        if not cleaned:
            unresolved["<EMPTY>"] = unresolved.get("<EMPTY>", 0) + 1
            continue
        res = resolve_village(cleaned)
        if not res:
            trans = transliterate_to_roman(cleaned)
            # Find close matches in vp_names
            matches = [v.name for v in all_vps if trans.lower() in v.village_name.lower() or v.village_name.lower() in trans.lower()]
            unresolved[cleaned] = {
                "count": unresolved.get(cleaned, {}).get("count", 0) + 1,
                "translit": trans,
                "potential_matches": matches[:3]
            }

    print(f"Total distinct unresolved village names: {len(unresolved)}")
    for v, info in sorted(unresolved.items(), key=lambda x: -x[1]["count"] if isinstance(x[1], dict) else -x[1])[:40]:
        print(f"  '{v}': {info}")
