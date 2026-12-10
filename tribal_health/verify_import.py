import frappe

def verify_import():
    vhe_count = frappe.db.count("Village Health Education")
    raw_count = frappe.db.count("Raw Village Health Education")
    topic_count = frappe.db.count("Village Health Education Topic")
    loc_count = frappe.db.count("Village Health Education Location")
    files_count = frappe.db.count("File", {"attached_to_doctype": "Village Health Education"})

    print("=== DATABASE VERIFICATION ===")
    print(f"Total Village Health Education records: {vhe_count}")
    print(f"Total Raw Village Health Education records: {raw_count}")
    print(f"Total Topic entries (Child table): {topic_count}")
    print(f"Total Location entries (Child table): {loc_count}")
    print(f"Total Photos attached & managed: {files_count}")
    print("==============================")
    
    # Sample 3 recent records with children
    recent_vhes = frappe.get_all("Village Health Education", fields=["name", "date", "village", "area", "total_number_of_participants", "raw_village_health_education"], limit=3, order_by="creation desc")
    for doc in recent_vhes:
        topics = frappe.get_all("Village Health Education Topic", filters={"parent": doc.name}, fields=["topic"])
        locs = frappe.get_all("Village Health Education Location", filters={"parent": doc.name}, fields=["location_name", "number_of_participants", "photo"])
        print(f"\nRecord: {doc.name} | Date: {doc.date} | Village: {doc.village} | Area: {doc.area} | Participants: {doc.total_number_of_participants}")
        print(f"  Topics: {[t.topic for t in topics]}")
        print(f"  Locations: {[l.location_name + ' (' + str(l.number_of_participants) + ')' for l in locs]}")
