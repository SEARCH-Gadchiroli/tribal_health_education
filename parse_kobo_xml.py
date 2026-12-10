"""
Build the Kobo value-to-label mapping from a Kobo form's XLSForm XML export.

Usage:
    KOBO_XML=/path/to/form.xml python3 parse_kobo_xml.py

Writes tribal_health/public/kobo_mapping.json, which the webhook handler uses
to decode Kobo's internal choice codes into readable labels.
"""

import xml.etree.ElementTree as ET
import json
import os
import re

xml_file = os.environ.get("KOBO_XML", "kobo_form.xml")
tree = ET.parse(xml_file)
root = tree.getroot()

namespace = {
    'h': 'http://www.w3.org/1999/xhtml',
    'xf': 'http://www.w3.org/2002/xforms',
    'ev': 'http://www.w3.org/2001/xml-events',
    'xsd': 'http://www.w3.org/2001/XMLSchema',
    'jr': 'http://openrosa.org/javarosa',
    'orx': 'http://openrosa.org/xforms',
    'odk': 'http://www.opendatakit.org/xforms'
}

# 1. Extract all instances (itemsets) into a dictionary
instances = {}
for instance in root.findall('.//xf:instance[@id]', namespace):
    inst_id = instance.attrib['id']
    instances[inst_id] = {}
    for item in instance.findall('.//xf:item', namespace):
        name_elem = item.find('xf:name', namespace)
        label_elem = item.find('xf:label', namespace)
        if name_elem is not None and label_elem is not None:
            instances[inst_id][name_elem.text] = label_elem.text

print(f"Found {len(instances)} itemsets.")

# 2. Extract binds/selects to map fields to their itemsets
field_mappings = {}

# Find all select/select1 elements
for select in root.findall('.//xf:select', namespace) + root.findall('.//xf:select1', namespace):
    ref = select.attrib.get('ref', '')
    field_name = ref.split('/')[-1]  # Get the actual field name, e.g. __004
    
    # Kobo stores choices as <item> directly or via <itemset>
    itemset = select.find('xf:itemset', namespace)
    if itemset is not None:
        nodeset = itemset.attrib.get('nodeset', '')
        # extract ID from instance('id')/root/item
        match = re.search(r"instance\('([^']+)'\)", nodeset)
        if match:
            inst_id = match.group(1)
            if inst_id in instances:
                field_mappings[field_name] = instances[inst_id]
                
    # Also handle inline items
    else:
        mapping = {}
        for item in select.findall('xf:item', namespace):
            val = item.find('xf:value', namespace)
            label = item.find('xf:label', namespace)
            if val is not None and label is not None:
                # Sometimes label has ref, sometimes text
                label_text = label.text if label.text else ""
                mapping[val.text] = label_text
        if mapping:
            field_mappings[field_name] = mapping

# We will save this mapping to public dir
out_path = os.environ.get(
    "KOBO_MAPPING_OUT",
    os.path.join(os.path.dirname(os.path.abspath(__file__)),
                 "tribal_health", "public", "kobo_mapping.json"),
)
with open(out_path, 'w', encoding='utf-8') as f:
    json.dump(field_mappings, f, ensure_ascii=False, indent=4)

print(f"Generated Mapping JSON at {out_path} with {len(field_mappings)} fields mapped.")
