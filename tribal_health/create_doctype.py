import frappe

def create():
    doctype_name = "Village Health Education"
    
    if frappe.db.exists("DocType", doctype_name):
        print(f"DocType '{doctype_name}' already exists.")
        return

    doc = frappe.get_doc({
        "doctype": "DocType",
        "name": doctype_name,
        "module": "Tribal Health",
        "custom": 0,
        "istable": 0,
        "name_case": "Title Case",
        "autoname": "format:HE-{YYYY}-{MM}-{######}",
        "fields": [
            {"fieldname": "date", "fieldtype": "Date", "label": "Date"},
            {"fieldname": "select_vhe_topics", "fieldtype": "Data", "label": "Topics"},
            {"fieldname": "area", "fieldtype": "Data", "label": "Area"},
            {"fieldname": "villages_in_karwafa_area", "fieldtype": "Data", "label": "Villages in Karwafa Area"},
            {"fieldname": "villages_in_pendhari_area", "fieldtype": "Data", "label": "Villages in Pendhari Area"},
            {"fieldname": "villages_in_dhanora_area", "fieldtype": "Data", "label": "Villages in Dhanora Area"},
            {"fieldname": "villages_in_rangi_area", "fieldtype": "Data", "label": "Villages in Rangi Area"},
            {"fieldname": "villages_in_murumgao_area", "fieldtype": "Data", "label": "Villages in Murumgao Area"},
            {"fieldname": "was_village_health_education_session_conducted_", "fieldtype": "Data", "label": "Session Conducted?"},
            {"fieldname": "reason_for_not_conducting_session", "fieldtype": "Data", "label": "Reason For Not Conducting"},
            {"fieldname": "in_how_many_places_was_village_health_education_conducted_", "fieldtype": "Int", "label": "Number of Places"},
            {"fieldname": "location_1_name", "fieldtype": "Data", "label": "Location 1 Name"},
            {"fieldname": "location_1_number_of_participants", "fieldtype": "Int", "label": "Location 1 Participants"},
            {"fieldname": "location_2_name", "fieldtype": "Data", "label": "Location 2 Name"},
            {"fieldname": "location_2_number_of_participants", "fieldtype": "Int", "label": "Location 2 Participants"},
            {"fieldname": "location_3_name", "fieldtype": "Data", "label": "Location 3 Name"},
            {"fieldname": "location_3_number_of_participants", "fieldtype": "Int", "label": "Location 3 Participants"},
            {"fieldname": "location_4_name", "fieldtype": "Data", "label": "Location 4 Name"},
            {"fieldname": "location_4_number_of_participants", "fieldtype": "Int", "label": "Location 4 Participants"},
            {"fieldname": "total_number_of_participants", "fieldtype": "Int", "label": "Total Number of Participants"},
        ],
        "permissions": [
            {
                "role": "System Manager",
                "read": 1,
                "write": 1,
                "create": 1,
                "delete": 1
            }
        ]
    })
    
    doc.insert()
    frappe.db.commit()
    print(f"DocType '{doctype_name}' created successfully.")
