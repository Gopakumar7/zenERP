import psycopg2
from psycopg2.extensions import ISOLATION_LEVEL_AUTOCOMMIT
import sys

# CONFIGURATION
DB_HOST = 'localhost'
DB_USER = 'postgres'
DB_PASSWORD = 'postgres' # Credential Verified

def create_database():
    print(f"Attempting to connect to PostgreSQL at {DB_HOST} as {DB_USER}...")
    try:
        # Connect to the default 'postgres' database
        con = psycopg2.connect(
            dbname='postgres',
            user=DB_USER,
            password=DB_PASSWORD,
            host=DB_HOST
        )
        con.set_isolation_level(ISOLATION_LEVEL_AUTOCOMMIT)
        cur = con.cursor()
        
        # Check if exists
        cur.execute("SELECT 1 FROM pg_catalog.pg_database WHERE datname = 'mindzenerp'")
        exists = cur.fetchone()
        
        if not exists:
            print("Creating database 'mindzenerp'...")
            cur.execute('CREATE DATABASE mindzenerp;')
            print("SUCCESS: Database 'mindzenerp' created!")
        else:
            print("INFO: Database 'mindzenerp' already exists.")
            
        cur.close()
        con.close()
        
    except psycopg2.OperationalError as e:
        print("\nCONNECTION ERROR:")
        print(f"Could not connect to PostgreSQL. {e}")
        print("Possible reasons:")
        print("1. PostgreSQL is not installed or not running.")
        print("2. The password is incorrect. (Update DB_PASSWORD in this script)")
        print("3. The user 'postgres' does not exist.")
    except Exception as e:
        print(f"\nERROR: {e}")

if __name__ == "__main__":
    create_database()
