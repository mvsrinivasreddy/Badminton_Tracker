#!/usr/bin/env python3
"""
Script to view database contents
"""
import sqlite3
import os
import sys

def view_database(db_path):
    """View contents of a SQLite database"""
    if not os.path.exists(db_path):
        print(f"Error: Database file '{db_path}' not found!")
        return
    
    try:
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        
        print(f"=== Database: {db_path} ===\n")
        
        # Get all tables
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table';")
        tables = cursor.fetchall()
        
        print(f"Tables found: {[table[0] for table in tables]}\n")
        
        # View each table
        for table in tables:
            table_name = table[0]
            print(f"--- Table: {table_name} ---")
            
            # Get table schema
            cursor.execute(f"PRAGMA table_info({table_name});")
            columns = cursor.fetchall()
            print("Columns:")
            for col in columns:
                print(f"  {col[1]} ({col[2]})")
            
            # Get row count
            cursor.execute(f"SELECT COUNT(*) FROM {table_name};")
            count = cursor.fetchone()[0]
            print(f"Total rows: {count}")
            
            # Show sample data (first 5 rows)
            if count > 0:
                cursor.execute(f"SELECT * FROM {table_name} LIMIT 5;")
                rows = cursor.fetchall()
                print("Sample data:")
                for i, row in enumerate(rows, 1):
                    print(f"  Row {i}: {row}")
            
            print()
        
        conn.close()
        
    except Exception as e:
        print(f"Error reading database: {e}")

def main():
    if len(sys.argv) > 1:
        db_path = sys.argv[1]
    else:
        # Default to the most recent database file
        db_files = [
            'app.db',
            'production_app.db',
            'badminton_app_*.db'
        ]
        
        print("Available database files:")
        for pattern in db_files:
            if os.path.exists(pattern):
                print(f"  {pattern}")
        
        print("\nUsage: python view_database.py <database_file>")
        print("Example: python view_database.py app.db")
        return
    
    view_database(db_path)

if __name__ == '__main__':
    main() 