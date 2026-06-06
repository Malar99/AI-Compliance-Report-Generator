import psycopg2

conn = psycopg2.connect(
    database="compliance_checker",
    user="postgres",
    password="database",
    host="127.0.0.1",
    port="5432"
)

cursor = conn.cursor()

# Get all CAD files
cursor.execute("SELECT cad_id, thickness_mm, material FROM cad_files;")
cad_files = cursor.fetchall()

# Get thickness rule (example: rule_id = 1)
cursor.execute("SELECT rule_id, threshold_value FROM compliance_rules WHERE rule_name = 'Minimum Thickness Check';")
rule = cursor.fetchone()

rule_id = rule[0]
min_thickness = rule[1]

for cad in cad_files:
    cad_id = cad[0]
    thickness = cad[1]

    if thickness < min_thickness:
        status = "Fail"
        remarks = f"Thickness {thickness}mm is below required {min_thickness}mm"
    else:
        status = "Pass"
        remarks = "Thickness requirement satisfied"

    cursor.execute(
    """
    INSERT INTO validation_results (cad_id, rule_id, status, remarks)
    VALUES (%s, %s, %s, %s)
    ON CONFLICT (cad_id, rule_id)
    DO UPDATE SET
        status = EXCLUDED.status,
        remarks = EXCLUDED.remarks,
        validated_at = CURRENT_TIMESTAMP;
    """,
    (cad_id, rule_id, status, remarks)
)

conn.commit()
print("Validation completed successfully!")

conn.close()