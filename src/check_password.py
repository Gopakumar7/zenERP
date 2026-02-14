import psycopg2
from psycopg2 import OperationalError

COMMON_PASSWORDS = [
    'postgres',       # Most common default
    'password',       # We tried this
    'admin',
    'root',
    '',               # Empty password
    '123456',
    '1234',
    'Welcome123',     # Sometimes used in corporate images
    'Postgres123'
]

def check_password():
    print("Checking common passwords...")
    
    for pwd in COMMON_PASSWORDS:
        display_pwd = "<EMPTY>" if pwd == '' else pwd
        print(f"Trying password: '{display_pwd}' ... ", end='')
        
        try:
            con = psycopg2.connect(
                dbname='postgres',
                user='postgres',
                password=pwd,
                host='localhost'
            )
            con.close()
            print("SUCCESS! ✅")
            print(f"\nYour password is: '{display_pwd}'")
            print("Please update 'src/config/settings.py' and 'src/create_db.py' with this password.")
            return
        except OperationalError as e:
            if "password authentication failed" in str(e):
                print("Failed ❌")
            else:
                print(f"Error: {e}")
                return

    print("\nSorry, none of the common passwords worked.")
    print("You may need to reinstall or reset the password manually.")

if __name__ == "__main__":
    check_password()
