#!/usr/bin/env python3
"""
Script to check specific database content
"""
import sqlite3
import os

def check_database_content(db_path):
    """Check specific content of a SQLite database"""
    if not os.path.exists(db_path):
        print(f"Error: Database file '{db_path}' not found!")
        return
    
    try:
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        
        print(f"=== Database: {db_path} ===\n")
        
        # Check users
        print("--- USERS ---")
        cursor.execute("SELECT id, username, active, admin FROM user ORDER BY id;")
        users = cursor.fetchall()
        print(f"Total users: {len(users)}")
        for user in users:
            status = "Active" if user[2] else "Inactive"
            admin = "Admin" if user[3] else "User"
            print(f"  ID {user[0]}: {user[1]} ({status}, {admin})")
        
        print("\n--- MATCHES ---")
        cursor.execute("SELECT id, match_type, timestamp, user_id FROM match ORDER BY id;")
        matches = cursor.fetchall()
        print(f"Total matches: {len(matches)}")
        for match in matches:
            print(f"  Match {match[0]}: {match[1]} on {match[2]} (logged by user {match[3]})")
        
        print("\n--- TEAMS ---")
        cursor.execute("SELECT id, name, user1_id, user2_id FROM team ORDER BY id;")
        teams = cursor.fetchall()
        print(f"Total teams: {len(teams)}")
        for team in teams:
            print(f"  Team {team[0]}: {team[1]} (users {team[2]} & {team[3]})")
        
        print("\n--- ATTENDANCE ---")
        cursor.execute("SELECT COUNT(*) FROM attendance;")
        attendance_count = cursor.fetchone()[0]
        print(f"Total attendance records: {attendance_count}")
        
        conn.close()
        
    except Exception as e:
        print(f"Error reading database: {e}")

if __name__ == '__main__':
    # Check local database
    print("LOCAL DATABASE:")
    check_database_content('app.db')
    
    print("\n" + "="*50 + "\n")
    
    # Check production database if it exists
    if os.path.exists('production_app.db'):
        print("PRODUCTION DATABASE:")
        check_database_content('production_app.db')
    else:
        print("No production_app.db found. If you downloaded the exported database, rename it to 'production_app.db' and run this script again.") 