# ssaco_loan_system/setup.py
import os
import sqlite3
from datetime import datetime

def create_project_structure():
    """Create the necessary project directories and files"""
    
    # Create templates directory if it doesn't exist
    if not os.path.exists('templates'):
        os.makedirs('templates')
        print("✓ Created templates directory")
    
    # Create static directory if it doesn't exist
    if not os.path.exists('static'):
        os.makedirs('static')
        print("✓ Created static directory")
    
    print("✓ Project structure created successfully!")

def initialize_database():
    """Initialize the database with required tables and default data"""
    
    conn = sqlite3.connect('ssaco_loan.db')
    cursor = conn.cursor()
    
    # Create tables
    tables = [
        '''CREATE TABLE IF NOT EXISTS customers (
            customer_id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            phone TEXT,
            registration_date TEXT,
            credit_score INTEGER DEFAULT 700
        )''',
        
        '''CREATE TABLE IF NOT EXISTS loans (
            loan_id INTEGER PRIMARY KEY AUTOINCREMENT,
            loan_type TEXT NOT NULL,
            principal_amount REAL NOT NULL,
            interest_rate REAL NOT NULL,
            term_months INTEGER NOT NULL,
            status TEXT DEFAULT 'Pending',
            application_date TEXT,
            approval_date TEXT,
            customer_id INTEGER,
            FOREIGN KEY (customer_id) REFERENCES customers (customer_id)
        )''',
        
        '''CREATE TABLE IF NOT EXISTS payment_plans (
            plan_id INTEGER PRIMARY KEY AUTOINCREMENT,
            plan_name TEXT NOT NULL,
            interest_rate REAL NOT NULL,
            min_amount REAL,
            max_amount REAL,
            min_term INTEGER,
            max_term INTEGER
        )''',
        
        '''CREATE TABLE IF NOT EXISTS payments (
            payment_id INTEGER PRIMARY KEY AUTOINCREMENT,
            loan_id INTEGER,
            amount REAL NOT NULL,
            due_date TEXT,
            payment_date TEXT,
            status TEXT DEFAULT 'Pending',
            FOREIGN KEY (loan_id) REFERENCES loans (loan_id)
        )''',
        
        '''CREATE TABLE IF NOT EXISTS admins (
            admin_id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            role TEXT DEFAULT 'Manager'
        )'''
    ]
    
    for table_sql in tables:
        cursor.execute(table_sql)
    
    # Insert default payment plans
    payment_plans = [
        ('Standard Personal Loan', 0.12, 1000, 10000, 6, 24),
        ('Mortgage Loan', 0.08, 50000, 500000, 60, 360),
        ('Car Loan', 0.10, 5000, 50000, 12, 60),
        ('School Fees Loan', 0.09, 2000, 20000, 3, 12),
        ('Emergency Loan', 0.15, 500, 5000, 1, 6)
    ]
    
    cursor.executemany(
        'INSERT OR IGNORE INTO payment_plans (plan_name, interest_rate, min_amount, max_amount, min_term, max_term) VALUES (?, ?, ?, ?, ?, ?)',
        payment_plans
    )
    
    # Insert default admin
    cursor.execute(
        'INSERT OR IGNORE INTO admins (username, password, role) VALUES (?, ?, ?)',
        ('admin', 'admin123', 'Super Admin')
    )
    
    conn.commit()
    conn.close()
    print("✓ Database initialized successfully!")
    print("✓ Default admin credentials: username='admin', password='admin123'")

if __name__ == '__main__':
    print("Setting up Ssaco Loan Management System...")
    create_project_structure()
    initialize_database()
    print("\n🎉 Setup completed successfully!")
    print("\nTo run the application:")
    print("1. Install required packages: pip install flask")
    print("2. Run: python app.py")
    print("3. Open: http://localhost:5000")