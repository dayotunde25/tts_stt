#!/usr/bin/env python3
"""
Script to create an admin user for the TTS-STT application
"""

import sys
import os
from database import Database

def create_admin_user():
    """Create an admin user"""
    print("🔧 TTS-STT Admin User Creation")
    print("=" * 40)
    
    # Initialize database
    db = Database()
    
    # Get admin details
    print("\nEnter admin user details:")
    username = input("Username: ").strip()
    email = input("Email: ").strip()
    password = input("Password: ").strip()
    
    if not username or not email or not password:
        print("❌ All fields are required!")
        return False
    
    # Create admin user
    try:
        user_id = db.create_user(username, email, password, is_admin=True)
        if user_id:
            print(f"✅ Admin user created successfully!")
            print(f"   Username: {username}")
            print(f"   Email: {email}")
            print(f"   User ID: {user_id}")
            print(f"   Admin: Yes")
            return True
        else:
            print("❌ Failed to create admin user. Username or email might already exist.")
            return False
    except Exception as e:
        print(f"❌ Error creating admin user: {str(e)}")
        return False

def list_users():
    """List all users"""
    print("\n📋 Current Users:")
    print("-" * 40)
    
    db = Database()
    users = db.get_all_users()
    
    if not users:
        print("No users found.")
        return
    
    for user in users:
        status = "Active" if user['is_active'] else "Inactive"
        admin = "Admin" if user['is_admin'] else "User"
        print(f"ID: {user['id']} | {user['username']} ({user['email']}) | {admin} | {status}")

def main():
    """Main function"""
    if len(sys.argv) > 1 and sys.argv[1] == "--list":
        list_users()
        return
    
    print("This script will create an admin user for the TTS-STT application.")
    print("Make sure the database is initialized before running this script.")
    
    confirm = input("\nDo you want to continue? (y/N): ").strip().lower()
    if confirm != 'y':
        print("Operation cancelled.")
        return
    
    success = create_admin_user()
    
    if success:
        print("\n🎉 Admin user created successfully!")
        print("You can now login to the application with admin privileges.")
        print("Admin features:")
        print("  • User management")
        print("  • System statistics")
        print("  • Feedback management")
        print("  • Service control")
    else:
        print("\n❌ Failed to create admin user.")
    
    print("\nTo list all users, run: python create_admin.py --list")

if __name__ == "__main__":
    main()
