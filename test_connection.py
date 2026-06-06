import psycopg2

try:
    conn = psycopg2.connect(
    database="compliance_checker",
    user="postgres",
    password="database",
    host="localhost",
    port="5432"
)

    print("Connected successfully!")

    cursor = conn.cursor()
    cursor.execute("SELECT * FROM cad_files;")
    rows = cursor.fetchall()

    print("CAD Files:")
    for row in rows:
        print(row)

    conn.close()

except Exception as e:
    print("Error:", e)