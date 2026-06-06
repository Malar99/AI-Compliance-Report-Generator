import psycopg2

conn = psycopg2.connect(
    database="compliance_checker",
    user="postgres",
    password="database",
    host="127.0.0.1",
    port="5432"
)

cursor = conn.cursor()

# Fetch all CAD files
cursor.execute("SELECT cad_id, thickness_mm, material FROM cad_files;")
cad_files = cursor.fetchall()

# Fetch all rules
cursor.execute("SELECT rule_id, rule_name, rule_type, threshold_value FROM compliance_rules;")
rules = cursor.fetchall()

for cad in cad_files:
    cad_id, thickness, material = cad

    for rule in rules:
        rule_id, rule_name, rule_type, threshold = rule

        status = "Pass"
        remarks = ""

        # ---- Thickness Rule ----
        if rule_type == "Dimension":
            if thickness < threshold:
                status = "Fail"
                remarks = f"Thickness {thickness}mm is below required {threshold}mm"
            else:
                remarks = "Thickness requirement satisfied"

        # ---- Material Rule ----
        elif rule_type == "Material":

         cursor.execute("SELECT material_name FROM approved_materials;")
    approved = [row[0].lower() for row in cursor.fetchall()]

    if material.lower() not in approved:
        status = "Fail"
        remarks = f"Material {material} is not approved"
    else:
        remarks = "Material approved"
        # Insert result
        cursor.execute(
            """
            INSERT INTO validation_results (cad_id, rule_id, status, remarks)
            VALUES (%s, %s, %s, %s)
            """,
            (cad_id, rule_id, status, remarks)
        )

conn.commit()
print("All rules validated successfully!")
conn.close()