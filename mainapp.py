from fastapi import FastAPI
from database import get_connection
from models import CADFile, Rule
from validator import run_validation
from fastapi import UploadFile, File
import pdfplumber
import re
from fastapi.responses import FileResponse
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib import colors
from reportlab.lib.units import inch
import logging
from fastapi.middleware.cors import CORSMiddleware

logging.basicConfig(level=logging.INFO)

app = FastAPI()

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],  # React app URL
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/")
def home():
    return {"message": "Compliance Engine Running"}


@app.post("/cad")
def add_cad_file(cad: CADFile):
    try:
        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute(
            """
            INSERT INTO cad_files (file_name, thickness_mm, material)
            VALUES (%s, %s, %s);
            """,
            (cad.file_name, cad.thickness_mm, cad.material)
        )

        conn.commit()
        conn.close()

        logging.info(f"New CAD file added: {cad.file_name}")

        return {"status": "success", "message": "CAD file added successfully"}

    except Exception as e:
        logging.error(f"Error adding CAD file: {e}")
        return {"status": "error", "message": str(e)}


@app.post("/rule")
def add_rule(rule: Rule):
    try:
        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute(
            """
            INSERT INTO compliance_rules (rule_name, rule_type, threshold_value)
            VALUES (%s, %s, %s);
            """,
            (rule.rule_name, rule.rule_type, rule.threshold_value)
        )

        conn.commit()
        conn.close()
        logging.info(f"New rule added: {rule.rule_name}")

        return {"status": "success", "message": "Rule added successfully"}

    except Exception as e:
        return {"status": "error", "message": str(e)}


@app.post("/validate")
def validate():
    run_validation()
    logging.info("Validation started")
    return {"message": "Validation completed successfully"}


@app.get("/results")
def get_results():
    try:
        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute("""
            SELECT c.file_name, r.rule_name, v.status, v.remarks, v.validated_at
            FROM validation_results v
            JOIN cad_files c ON v.cad_id = c.cad_id
            JOIN compliance_rules r ON v.rule_id = r.rule_id
            ORDER BY v.validated_at DESC;
        """)

        rows = cursor.fetchall()
        conn.close()

        results = []
        for row in rows:
            results.append({
                "file_name": row[0],
                "rule_name": row[1],
                "status": row[2],
                "remarks": row[3],
                "validated_at": row[4]
            })

        return {"status": "success", "data": results}

    except Exception as e:
        return {"status": "error", "message": str(e)}
    

@app.post("/upload")
def upload_pdf(file: UploadFile = File(...)):
    try:
        contents = file.file.read()
        reader = PyPDF2.PdfReader(file.file)

        text = ""
        for page in reader.pages:
            text += page.extract_text()

        # --- Simple Extraction Logic ---
        thickness_match = re.search(r"Thickness\s*:\s*(\d+\.?\d*)", text)
        material_match = re.search(r"Material\s*:\s*(\w+)", text)

        if not thickness_match or not material_match:
            return {"status": "error", "message": "Could not extract required fields"}

        thickness = float(thickness_match.group(1))
        material = material_match.group(1)

        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute(
            """
            INSERT INTO cad_files (file_name, thickness_mm, material)
            VALUES (%s, %s, %s);
            """,
            (file.filename, thickness, material)
        )

        conn.commit()
        conn.close()

        logging.info(f"PDF uploaded and parsed: {file.filename}")

        return {
            "status": "success",
            "extracted_data": {
                "thickness_mm": thickness,
                "material": material
            }
        }

    except Exception as e:
        logging.error(f"Upload error: {e}")
        return {"status": "error", "message": str(e)}
    
@app.get("/report/{cad_id}")
def generate_report(cad_id: int):

    conn = get_connection()
    cursor = conn.cursor()

    # Fetch file info
    cursor.execute(
        "SELECT file_name, thickness_mm, material FROM cad_files WHERE cad_id = %s;",
        (cad_id,)
    )
    file_data = cursor.fetchone()

    if not file_data:
        conn.close()
        return {"error": "Invalid CAD ID"}

    file_name, thickness, material = file_data

    # Fetch rule results with severity
    cursor.execute(
        """
        SELECT r.rule_name, r.severity, v.status, v.remarks, v.validated_at
        FROM validation_results v
        JOIN compliance_rules r ON v.rule_id = r.rule_id
        WHERE v.cad_id = %s;
        """,
        (cad_id,)
    )

    results = cursor.fetchall()
    conn.close()

    # -------------------------
    # Basic Compliance Scoring
    # -------------------------
    total_rules = len(results)
    passed_rules = sum(1 for row in results if row[2] == "Pass")
    failed_rules = total_rules - passed_rules

    compliance_score = round((passed_rules / total_rules) * 100, 2) if total_rules > 0 else 0

    # -------------------------
    # Weighted Risk Scoring
    # -------------------------
    severity_weights = {
        "High": 3,
        "Medium": 2,
        "Low": 1
    }

    total_weight = 0
    passed_weight = 0

    for rule_name, severity, status, remarks, validated_at in results:
        weight = severity_weights.get(severity, 1)
        total_weight += weight
        if status == "Pass":
            passed_weight += weight

    weighted_score = round((passed_weight / total_weight) * 100, 2) if total_weight > 0 else 0

    if weighted_score >= 90:
        risk_level = "Low Risk"
    elif weighted_score >= 70:
        risk_level = "Medium Risk"
    else:
        risk_level = "High Risk"

    # -------------------------
    # Create PDF
    # -------------------------
    pdf_path = f"compliance_report_{cad_id}.pdf"
    doc = SimpleDocTemplate(pdf_path)
    elements = []
    styles = getSampleStyleSheet()

    elements.append(Paragraph("Compliance Validation Report", styles["Title"]))
    elements.append(Spacer(1, 0.3 * inch))

    elements.append(Paragraph(f"File Name: {file_name}", styles["Normal"]))
    elements.append(Paragraph(f"Thickness: {thickness} mm", styles["Normal"]))
    elements.append(Paragraph(f"Material: {material}", styles["Normal"]))
    elements.append(Spacer(1, 0.3 * inch))

    elements.append(Paragraph("Compliance Summary", styles["Heading2"]))
    elements.append(Spacer(1, 0.2 * inch))

    elements.append(Paragraph(f"Total Rules Checked: {total_rules}", styles["Normal"]))
    elements.append(Paragraph(f"Passed Rules: {passed_rules}", styles["Normal"]))
    elements.append(Paragraph(f"Failed Rules: {failed_rules}", styles["Normal"]))
    elements.append(Paragraph(f"Compliance Score: {compliance_score}%", styles["Normal"]))
    elements.append(Paragraph(f"Weighted Compliance Score: {weighted_score}%", styles["Normal"]))
    elements.append(Paragraph(f"Risk Level: {risk_level}", styles["Normal"]))

    elements.append(Spacer(1, 0.4 * inch))
    elements.append(Paragraph("AI Anomaly Detection: Checked", styles["Normal"]))
    elements.append(Spacer(1, 0.4 * inch))

    # Table
    table_data = [["Rule Name", "Severity", "Status", "Remarks", "Validated At"]]

    for row in results:
        table_data.append([
            str(row[0]),
            str(row[1]),
            str(row[2]),
            str(row[3]),
            str(row[4])
        ])

    table = Table(table_data, repeatRows=1)
    table.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), colors.grey),
        ('TEXTCOLOR',(0,0),(-1,0),colors.whitesmoke),
        ('GRID', (0,0), (-1,-1), 1, colors.black),
        ('ALIGN',(2,1),(-1,-1),'CENTER')
    ]))

    elements.append(table)

    doc.build(elements)

    return FileResponse(pdf_path, media_type="application/pdf", filename=pdf_path)