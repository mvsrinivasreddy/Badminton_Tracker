#!/usr/bin/env python3
"""
Script to check user information and help with login
"""
from app import app, db
from app.models import User
from werkzeug.security import generate_password_hash

def check_users():
    with app.app_context():
        print("=== USER INFORMATION ===\n")
        
        users = User.query.all()
        print(f"Total users: {len(users)}")
        print()
        
        for user in users:
            status = "Active" if user.active else "Inactive"
            admin = "Admin" if user.admin else "User"
            print(f"ID {user.id}: {user.username} ({status}, {admin})")
        
        print("\n=== LOGIN HELP ===")
        print("If you can't login, you can reset passwords using the script below.")
        print("Or use the admin password reset feature in the web interface.")

def reset_user_password(username, new_password):
    """Reset a user's password"""
    with app.app_context():
        user = User.query.filter_by(username=username).first()
        if user:
            user.set_password(new_password)
            db.session.commit()
            print(f"Password reset successfully for {username}")
        else:
            print(f"User {username} not found!")

def create_test_admin():
    """Create a test admin user if none exists"""
    with app.app_context():
        admin_users = User.query.filter_by(admin=True, active=True).all()
        if not admin_users:
            print("No active admin users found. Creating test admin...")
            test_admin = User(
                username='admin',
                active=True,
                admin=True
            )
            test_admin.set_password('admin123')
            db.session.add(test_admin)
            db.session.commit()
            print("Created test admin user:")
            print("Username: admin")
            print("Password: admin123")
        else:
            print(f"Found {len(admin_users)} active admin users")

if __name__ == '__main__':
    import sys
    
    if len(sys.argv) > 1:
        command = sys.argv[1]
        
        if command == 'reset' and len(sys.argv) >= 4:
            username = sys.argv[2]
            password = sys.argv[3]
            reset_user_password(username, password)
        elif command == 'create-admin':
            create_test_admin()
        else:
            print("Usage:")
            print("  python check_users.py                    # List all users")
            print("  python check_users.py reset <user> <pass> # Reset password")
            print("  python check_users.py create-admin        # Create test admin")
    else:
        check_users()
        print("\nTo reset a password:")
        print("  python check_users.py reset Piper newpassword")
        print("\nTo create a test admin:")
        print("  python check_users.py create-admin") 