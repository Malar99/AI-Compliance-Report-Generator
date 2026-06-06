from database import get_connection
import logging
from sklearn.ensemble import IsolationForest
import numpy as np


def run_validation():
    logging.info("Validation started")

    conn = get_connection()
    cursor = conn.cursor()

    # -----------------------------
    # Fetch CAD Files
    # -----------------------------
    cursor.execute("SELECT cad_id, thickness_mm, material FROM cad_files;")
    cad_files = cursor.fetchall()

    # -----------------------------
    # Fetch Rules
    # -----------------------------
    cursor.execute("SELECT rule_id, rule_name, rule_type, threshold_value FROM compliance_rules;")
    rules = cursor.fetchall()

    # -----------------------------
    # Fetch Approved Materials ONCE (Optimized)
    # -----------------------------
    cursor.execute("SELECT material_name FROM approved_materials;")
    approved_materials = [row[0].strip().lower() for row in cursor.fetchall()]

    # -----------------------------
    # AI Anomaly Detection Setup
    # -----------------------------
    thickness_values = [cad[1] for cad in cad_files if cad[1] is not None]

    anomaly_flags = []

    if len(thickness_values) > 5:
        model = IsolationForest(contamination=0.1, random_state=42)
        data = np.array(thickness_values).reshape(-1, 1)
        model.fit(data)
        anomaly_flags = model.predict(data)
    else:
        anomaly_flags = [1] * len(thickness_values)  # No anomaly if too few samples

    # -----------------------------
    # Validation Loop
    # -----------------------------
    for index, cad in enumerate(cad_files):
        cad_id, thickness, material = cad

        for rule in rules:
            rule_id, rule_name, rule_type, threshold = rule

            status = "Pass"
            remarks = ""

            # -------- Dimension Rule --------
            if rule_type == "Dimension":
                if thickness < threshold:
                    status = "Fail"
                    remarks = f"Thickness {thickness}mm is below required {threshold}mm"
                else:
                    remarks = "Thickness requirement satisfied"

            # -------- Material Rule --------
            elif rule_type == "Material":
                if material.strip().lower() not in approved_materials:
                    status = "Fail"
                    remarks = f"Material {material} is not approved"
                else:
                    remarks = "Material approved"

            # Store Rule Result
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

        # -----------------------------
        # AI Anomaly Check (Thickness)
        # -----------------------------
        if len(anomaly_flags) > index and anomaly_flags[index] == -1:
            logging.warning(f"Anomaly detected in CAD ID {cad_id}")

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
                (cad_id, 9999, "Fail", "AI Anomaly detected in thickness")
            )

    conn.commit()
    logging.info("Validation completed")
    conn.close()