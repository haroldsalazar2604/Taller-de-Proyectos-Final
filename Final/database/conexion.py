import os

import pyodbc


def get_connection():
    connection_string = os.environ.get("SQLSERVER_CONNECTION_STRING")
    if not connection_string:
        server = os.environ.get("SQLSERVER_SERVER", "localhost")
        database = os.environ.get("SQLSERVER_DATABASE", "BD_CitasMedicas")
        driver = os.environ.get("SQLSERVER_DRIVER", "ODBC Driver 18 for SQL Server")
        username = os.environ.get("SQLSERVER_USER")
        password = os.environ.get("SQLSERVER_PASSWORD")
        encrypt = os.environ.get("SQLSERVER_ENCRYPT", "yes")
        trust_certificate = os.environ.get("SQLSERVER_TRUST_CERTIFICATE", "yes")
        if username:
            authentication = f"UID={username};PWD={password or ''};"
        else:
            authentication = "Trusted_Connection=yes;"
        connection_string = (
            f"DRIVER={{{driver}}};SERVER={server};DATABASE={database};"
            f"{authentication}Encrypt={encrypt};TrustServerCertificate={trust_certificate};"
        )
    return pyodbc.connect(connection_string, timeout=5)
