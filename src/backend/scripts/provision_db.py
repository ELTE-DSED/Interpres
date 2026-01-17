import psycopg2
from psycopg2.extensions import ISOLATION_LEVEL_AUTOCOMMIT
import os

SUPERUSER = "postgres"
PASSWORD = "interpres_secret"
HOST = "127.0.0.1"
PORT = "5432"

TARGET_USER = "interpres"
TARGET_PASSWORD = "interpres_secret"
TARGET_DB = "interpres"

def provision():
    print("Connecting as superuser to provision DB...")
    try:
        # Connect to 'postgres' db to perform admin tasks
        conn = psycopg2.connect(
            host=HOST,
            port=PORT,
            user=SUPERUSER,
            password=PASSWORD,
            dbname="postgres"
        )
        conn.set_isolation_level(ISOLATION_LEVEL_AUTOCOMMIT)
        cursor = conn.cursor()
        
        # 1. Create User
        print(f"Checking if user '{TARGET_USER}' exists...")
        cursor.execute("SELECT 1 FROM pg_roles WHERE rolname=%s", (TARGET_USER,))
        if not cursor.fetchone():
            print(f"Creating user '{TARGET_USER}'...")
            cursor.execute(f"CREATE USER {TARGET_USER} WITH PASSWORD '{TARGET_PASSWORD}';")
            cursor.execute(f"ALTER USER {TARGET_USER} CREATEDB;")
        else:
            print(f"User '{TARGET_USER}' already exists.")

        # 2. Create Database
        print(f"Checking if database '{TARGET_DB}' exists...")
        cursor.execute("SELECT 1 FROM pg_database WHERE datname=%s", (TARGET_DB,))
        if not cursor.fetchone():
            print(f"Creating database '{TARGET_DB}'...")
            # Owner = TARGET_USER
            cursor.execute(f"CREATE DATABASE {TARGET_DB} OWNER {TARGET_USER};")
        else:
            print(f"Database '{TARGET_DB}' already exists.")

        cursor.close()
        conn.close()
        print("Provisioning complete!")
        
    except Exception as e:
        print(f"Provisioning failed: {e}")
        exit(1)

if __name__ == "__main__":
    provision()
