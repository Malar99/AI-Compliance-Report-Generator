import psycopg2

def get_connection():
    try:
        return psycopg2.connect(
            database="compliance_checker",
            user="postgres",
            password="database",
            host="127.0.0.1",
            port="5432"
        )
    except Exception as e:
        print("Database connection failed:", e)
        raise