
from app import create_app
from app.database import get_db_connection
from werkzeug.security import generate_password_hash
from getpass import getpass

app = create_app()

with app.app_context():
    email = input("Enter admin email: ")
    password = getpass("Enter your new password: ")
    confirm_password = getpass("Confirm your new password: ")

    if len(password) < 8:
        print("Password must be at least 8 characters.")
    elif password != confirm_password:
        print("Passwords do not match.")
    else:
        connection = get_db_connection()

        result = connection.execute("""
            UPDATE users
            SET password_hash = ?
            WHERE email = ? AND role = 'admin'
        """, (generate_password_hash(password), email))

        connection.commit()

        if result.rowcount > 0:
            print("Admin password updated successfully!")
        else:
            print("Admin account not found.")

        connection.close()
