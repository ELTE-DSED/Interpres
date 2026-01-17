import psycopg2
import os

def try_connect(user, password, dbname):
    print(f"Trying to connect as user='{user}' dbname='{dbname}'...")
    try:
        conn = psycopg2.connect(
            host="127.0.0.1",
            port="5432",
            user=user,
            password=password,
            dbname=dbname
        )
        print("SUCCESS!")
        conn.close()
        return True
    except Exception as e:
        print(f"FAILED: {e}")
        return False

if __name__ == "__main__":
    # 1. Expected
    try_connect("interpres", "interpres_secret", "interpres")
    
    # 2. Postgres default
    try_connect("postgres", "interpres_secret", "postgres")
    
    # 3. Postgres default with dbname interpres
    try_connect("postgres", "interpres_secret", "interpres")
