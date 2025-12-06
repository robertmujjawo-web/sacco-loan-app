

from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify, send_file
import sqlite3
from datetime import datetime, timedelta
import io
import csv

app = Flask(__name__)
app.secret_key = 'ssaco_loan_system_secret_key_2024'

# Initialize database
def init_db():
    conn = sqlite3.connect('ssaco_loan.db')
    cursor = conn.cursor()
    
    # Create tables
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS customers (
            customer_id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            phone TEXT,
            registration_date TEXT,
            credit_score INTEGER DEFAULT 700
        )
    ''')
    
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS loans (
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
        )
    ''')
    
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS payment_plans (
            plan_id INTEGER PRIMARY KEY AUTOINCREMENT,
            plan_name TEXT NOT NULL,
            interest_rate REAL NOT NULL,
            min_amount REAL,
            max_amount REAL,
            min_term INTEGER,
            max_term INTEGER
        )
    ''')
    
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS payments (
            payment_id INTEGER PRIMARY KEY AUTOINCREMENT,
            loan_id INTEGER,
            amount REAL NOT NULL,
            due_date TEXT,
            payment_date TEXT,
            status TEXT DEFAULT 'Pending',
            FOREIGN KEY (loan_id) REFERENCES loans (loan_id)
        )
    ''')
    
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS admins (
            admin_id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            role TEXT DEFAULT 'Manager'
        )
    ''')
    
    # Insert default data
    cursor.execute('''
        INSERT OR IGNORE INTO payment_plans (plan_name, interest_rate, min_amount, max_amount, min_term, max_term)
        VALUES 
        ('Standard Personal Loan', 0.12, 1000, 10000, 6, 24),
        ('Mortgage Loan', 0.08, 50000, 500000, 60, 360),
        ('Car Loan', 0.10, 5000, 50000, 12, 60),
        ('School Fees Loan', 0.09, 2000, 20000, 3, 12),
        ('Emergency Loan', 0.15, 500, 5000, 1, 6)
    ''')
    
    cursor.execute('''
        INSERT OR IGNORE INTO admins (username, password, role)
        VALUES ('admin', 'admin123', 'Super Admin')
    ''')
    
    conn.commit()
    conn.close()

# Database helper functions
def get_db_connection():
    conn = sqlite3.connect('ssaco_loan.db')
    conn.row_factory = sqlite3.Row
    return conn

# Utility functions
def calculate_overdue_fine(due_date_str, amount):
    """Calculate overdue fine based on days late"""
    try:
        due_date = datetime.strptime(due_date_str, "%Y-%m-%d")
        today = datetime.now()
        days_late = (today - due_date).days
        
        if days_late <= 0:
            return 0
        
        # Fine calculation: 1% of payment amount per week late, capped at 20%
        fine_rate = min(0.20, (days_late // 7) * 0.01)
        return amount * fine_rate
    except:
        return 0

def days_between(date1_str, date2_str):
    """Calculate days between two dates"""
    try:
        date1 = datetime.strptime(date1_str, "%Y-%m-%d")
        date2 = datetime.strptime(date2_str, "%Y-%m-%d")
        return (date2 - date1).days
    except:
        return 0

# Context processor to make functions available in templates
@app.context_processor
def utility_processor():
    return {
        'calculate_overdue_fine': calculate_overdue_fine,
        'today': datetime.now().strftime("%Y-%m-%d")
    }

# Routes
@app.route('/')
def index():
    return render_template('index.html')

@app.route('/customer/login', methods=['GET', 'POST'])
def customer_login():
    if request.method == 'POST':
        email = request.form['email']
        
        conn = get_db_connection()
        customer = conn.execute(
            'SELECT * FROM customers WHERE email = ?', (email,)
        ).fetchone()
        conn.close()
        
        if customer:
            session['customer_id'] = customer['customer_id']
            session['customer_name'] = customer['name']
            session['user_type'] = 'customer'
            flash('Login successful!', 'success')
            return redirect(url_for('customer_dashboard'))
        else:
            flash('Customer not found. Please register first.', 'error')
    
    return render_template('customer_login.html')

@app.route('/customer/register', methods=['GET', 'POST'])
def customer_register():
    if request.method == 'POST':
        name = request.form['name']
        email = request.form['email']
        phone = request.form['phone']
        
        try:
            conn = get_db_connection()
            cursor = conn.cursor()
            cursor.execute(
                'INSERT INTO customers (name, email, phone, registration_date) VALUES (?, ?, ?, ?)',
                (name, email, phone, datetime.now().strftime("%Y-%m-%d"))
            )
            customer_id = cursor.lastrowid
            conn.commit()
            conn.close()
            
            session['customer_id'] = customer_id
            session['customer_name'] = name
            session['user_type'] = 'customer'
            flash('Registration successful!', 'success')
            return redirect(url_for('customer_dashboard'))
        
        except sqlite3.IntegrityError:
            flash('Email already exists. Please use a different email.', 'error')
    
    return render_template('customer_register.html')

@app.route('/customer/dashboard')
def customer_dashboard():
    if 'customer_id' not in session or session['user_type'] != 'customer':
        return redirect(url_for('customer_login'))
    
    customer_id = session['customer_id']
    
    conn = get_db_connection()
    
    # Get customer loans
    loans = conn.execute('''
        SELECT * FROM loans 
        WHERE customer_id = ? 
        ORDER BY application_date DESC
    ''', (customer_id,)).fetchall()
    
    # Get payment plans
    payment_plans = conn.execute('SELECT * FROM payment_plans').fetchall()
    
    # Get upcoming payments
    upcoming_payments = conn.execute('''
        SELECT p.*, l.loan_type 
        FROM payments p 
        JOIN loans l ON p.loan_id = l.loan_id 
        WHERE l.customer_id = ? AND p.status = "Pending" 
        ORDER BY p.due_date 
        LIMIT 5
    ''', (customer_id,)).fetchall()
    
    conn.close()
    
    return render_template('customer_dashboard.html', 
                         loans=loans, 
                         payment_plans=payment_plans,
                         upcoming_payments=upcoming_payments)

@app.route('/apply_loan', methods=['POST'])
def apply_loan():
    if 'customer_id' not in session:
        return redirect(url_for('customer_login'))
    
    loan_type = request.form['loan_type']
    principal_amount = float(request.form['principal_amount'])
    term_months = int(request.form['term_months'])
    customer_id = session['customer_id']
    
    # Get interest rate for the selected loan type
    conn = get_db_connection()
    plan = conn.execute(
        'SELECT * FROM payment_plans WHERE plan_name = ?', (loan_type,)
    ).fetchone()
    conn.close()
    
    if plan:
        interest_rate = plan['interest_rate']
        
        # Save loan application
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute(
            'INSERT INTO loans (loan_type, principal_amount, interest_rate, term_months, status, application_date, customer_id) VALUES (?, ?, ?, ?, ?, ?, ?)',
            (loan_type, principal_amount, interest_rate, term_months, 'Pending', datetime.now().strftime("%Y-%m-%d %H:%M:%S"), customer_id)
        )
        loan_id = cursor.lastrowid
        
        # Generate payment schedule
        monthly_rate = interest_rate / 12
        n = term_months
        if monthly_rate == 0:
            monthly_payment = principal_amount / n
        else:
            monthly_payment = (principal_amount * monthly_rate * (1 + monthly_rate) ** n) / ((1 + monthly_rate) ** n - 1)
        
        balance = principal_amount
        for month in range(1, term_months + 1):
            interest = balance * monthly_rate
            principal = monthly_payment - interest
            balance -= principal
            due_date = (datetime.now() + timedelta(days=30*month)).strftime("%Y-%m-%d")
            
            cursor.execute(
                'INSERT INTO payments (loan_id, amount, due_date, status) VALUES (?, ?, ?, ?)',
                (loan_id, monthly_payment, due_date, 'Pending')
            )
        
        conn.commit()
        conn.close()
        
        flash('Loan application submitted successfully!', 'success')
    
    return redirect(url_for('customer_dashboard'))

@app.route('/loan_details/<int:loan_id>')
def loan_details(loan_id):
    if 'customer_id' not in session:
        return redirect(url_for('customer_login'))
    
    conn = get_db_connection()
    
    loan = conn.execute(
        'SELECT * FROM loans WHERE loan_id = ?', (loan_id,)
    ).fetchone()
    
    payments = conn.execute(
        'SELECT * FROM payments WHERE loan_id = ? ORDER BY due_date', (loan_id,)
    ).fetchall()
    
    conn.close()
    
    return render_template('loan_details.html', loan=loan, payments=payments)

@app.route('/make_payment/<int:payment_id>', methods=['POST'])
def make_payment(payment_id):
    if 'customer_id' not in session:
        return redirect(url_for('customer_login'))
    
    conn = get_db_connection()
    
    # Update payment status
    conn.execute(
        'UPDATE payments SET status = "Paid", payment_date = ? WHERE payment_id = ?',
        (datetime.now().strftime("%Y-%m-%d"), payment_id)
    )
    
    conn.commit()
    conn.close()
    
    flash('Payment made successfully!', 'success')
    return redirect(url_for('customer_dashboard'))

@app.route('/admin/login', methods=['GET', 'POST'])
def admin_login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        
        conn = get_db_connection()
        admin = conn.execute(
            'SELECT * FROM admins WHERE username = ? AND password = ?', (username, password)
        ).fetchone()
        conn.close()
        
        if admin:
            session['admin_id'] = admin['admin_id']
            session['admin_username'] = admin['username']
            session['user_type'] = 'admin'
            flash('Admin login successful!', 'success')
            return redirect(url_for('admin_dashboard'))
        else:
            flash('Invalid admin credentials.', 'error')
    
    return render_template('admin_login.html')

@app.route('/admin/dashboard')
def admin_dashboard():
    if 'admin_id' not in session or session['user_type'] != 'admin':
        return redirect(url_for('admin_login'))
    
    conn = get_db_connection()
    
    # Get statistics
    total_customers = conn.execute('SELECT COUNT(*) FROM customers').fetchone()[0]
    total_loans = conn.execute('SELECT COUNT(*) FROM loans').fetchone()[0]
    pending_loans = conn.execute('SELECT COUNT(*) FROM loans WHERE status = "Pending"').fetchone()[0]
    total_loan_amount = conn.execute('SELECT SUM(principal_amount) FROM loans WHERE status = "Approved"').fetchone()[0] or 0
    
    # Get pending loans with customer details
    pending_loans_details = conn.execute('''
        SELECT l.*, c.name, c.email, c.phone 
        FROM loans l 
        JOIN customers c ON l.customer_id = c.customer_id 
        WHERE l.status = "Pending"
    ''').fetchall()
    
    # Get overdue payments
    today = datetime.now().strftime("%Y-%m-%d")
    overdue_payments = conn.execute('''
        SELECT p.*, c.name, l.loan_type, l.principal_amount
        FROM payments p
        JOIN loans l ON p.loan_id = l.loan_id
        JOIN customers c ON l.customer_id = c.customer_id
        WHERE p.due_date < ? AND p.status = "Pending"
    ''', (today,)).fetchall()
    
    conn.close()
    
    return render_template('admin_dashboard.html',
                         total_customers=total_customers,
                         total_loans=total_loans,
                         pending_loans=pending_loans,
                         total_loan_amount=total_loan_amount,
                         pending_loans_details=pending_loans_details,
                         overdue_payments=overdue_payments)

@app.route('/admin/process_loan/<int:loan_id>/<action>')
def process_loan(loan_id, action):
    if 'admin_id' not in session:
        return redirect(url_for('admin_login'))
    
    conn = get_db_connection()
    
    if action == 'approve':
        conn.execute(
            'UPDATE loans SET status = "Approved", approval_date = ? WHERE loan_id = ?',
            (datetime.now().strftime("%Y-%m-%d %H:%M:%S"), loan_id)
        )
        flash('Loan approved successfully!', 'success')
    elif action == 'reject':
        conn.execute(
            'UPDATE loans SET status = "Rejected" WHERE loan_id = ?',
            (loan_id,)
        )
        flash('Loan rejected!', 'warning')
    
    conn.commit()
    conn.close()
    
    return redirect(url_for('admin_dashboard'))

# NEW BACKEND FUNCTIONS FOR QUICK ACTIONS

@app.route('/admin/send_reminders', methods=['POST'])
def send_payment_reminders():
    """Send payment reminders to customers with upcoming or overdue payments"""
    if 'admin_id' not in session:
        return redirect(url_for('admin_login'))
    
    conn = get_db_connection()
    today = datetime.now().strftime("%Y-%m-%d")
    
    # Find overdue payments
    overdue_payments = conn.execute('''
        SELECT p.*, c.name, c.email, l.loan_type 
        FROM payments p
        JOIN loans l ON p.loan_id = l.loan_id
        JOIN customers c ON l.customer_id = c.customer_id
        WHERE p.due_date < ? AND p.status = "Pending"
    ''', (today,)).fetchall()
    
    # Find payments due in next 7 days
    next_week = (datetime.now() + timedelta(days=7)).strftime("%Y-%m-%d")
    upcoming_payments = conn.execute('''
        SELECT p.*, c.name, c.email, l.loan_type 
        FROM payments p
        JOIN loans l ON p.loan_id = l.loan_id
        JOIN customers c ON l.customer_id = c.customer_id
        WHERE p.due_date BETWEEN ? AND ? AND p.status = "Pending"
    ''', (today, next_week)).fetchall()
    
    conn.close()
    
    # In a real system, you would send actual emails/SMS here
    # For demo, we'll just count the reminders
    
    total_reminders = len(overdue_payments) + len(upcoming_payments)
    
    flash(f'Payment reminders sent to {total_reminders} customers! ({len(overdue_payments)} overdue, {len(upcoming_payments)} upcoming)', 'success')
    return redirect(url_for('admin_dashboard'))

@app.route('/admin/generate_reports')
def generate_reports():
    """Generate and download various reports"""
    if 'admin_id' not in session:
        return redirect(url_for('admin_login'))
    
    report_type = request.args.get('type', 'loans')
    
    conn = get_db_connection()
    
    if report_type == 'loans':
        # Loans report
        loans = conn.execute('''
            SELECT l.*, c.name, c.email, c.phone 
            FROM loans l 
            JOIN customers c ON l.customer_id = c.customer_id 
            ORDER BY l.application_date DESC
        ''').fetchall()
        
        output = io.StringIO()
        writer = csv.writer(output)
        
        # Write header
        writer.writerow(['Loan ID', 'Customer Name', 'Email', 'Phone', 'Loan Type', 'Amount', 'Interest Rate', 'Term', 'Status', 'Application Date', 'Approval Date'])
        
        # Write data
        for loan in loans:
            writer.writerow([
                loan['loan_id'],
                loan['name'],
                loan['email'],
                loan['phone'],
                loan['loan_type'],
                loan['principal_amount'],
                loan['interest_rate'],
                loan['term_months'],
                loan['status'],
                loan['application_date'],
                loan['approval_date'] or 'N/A'
            ])
        
        output.seek(0)
        return send_file(
            io.BytesIO(output.getvalue().encode('utf-8')),
            mimetype='text/csv',
            as_attachment=True,
            download_name=f'loans_report_{datetime.now().strftime("%Y%m%d")}.csv'
        )
    
    elif report_type == 'payments':
        # Payments report
        payments = conn.execute('''
            SELECT p.*, c.name, l.loan_type, l.principal_amount
            FROM payments p
            JOIN loans l ON p.loan_id = l.loan_id
            JOIN customers c ON l.customer_id = c.customer_id
            ORDER BY p.due_date DESC
        ''').fetchall()
        
        output = io.StringIO()
        writer = csv.writer(output)
        
        # Write header
        writer.writerow(['Payment ID', 'Customer Name', 'Loan Type', 'Amount Due', 'Due Date', 'Payment Date', 'Status', 'Loan Amount'])
        
        # Write data
        for payment in payments:
            writer.writerow([
                payment['payment_id'],
                payment['name'],
                payment['loan_type'],
                payment['amount'],
                payment['due_date'],
                payment['payment_date'] or 'Not Paid',
                payment['status'],
                payment['principal_amount']
            ])
        
        output.seek(0)
        return send_file(
            io.BytesIO(output.getvalue().encode('utf-8')),
            mimetype='text/csv',
            as_attachment=True,
            download_name=f'payments_report_{datetime.now().strftime("%Y%m%d")}.csv'
        )
    
    elif report_type == 'customers':
        # Customers report
        customers = conn.execute('''
            SELECT c.*, 
                   COUNT(l.loan_id) as total_loans,
                   SUM(CASE WHEN l.status = 'Approved' THEN 1 ELSE 0 END) as approved_loans
            FROM customers c 
            LEFT JOIN loans l ON c.customer_id = l.customer_id 
            GROUP BY c.customer_id
            ORDER BY c.registration_date DESC
        ''').fetchall()
        
        output = io.StringIO()
        writer = csv.writer(output)
        
        # Write header
        writer.writerow(['Customer ID', 'Name', 'Email', 'Phone', 'Registration Date', 'Credit Score', 'Total Loans', 'Approved Loans'])
        
        # Write data
        for customer in customers:
            writer.writerow([
                customer['customer_id'],
                customer['name'],
                customer['email'],
                customer['phone'],
                customer['registration_date'],
                customer['credit_score'],
                customer['total_loans'],
                customer['approved_loans']
            ])
        
        output.seek(0)
        return send_file(
            io.BytesIO(output.getvalue().encode('utf-8')),
            mimetype='text/csv',
            as_attachment=True,
            download_name=f'customers_report_{datetime.now().strftime("%Y%m%d")}.csv'
        )
    
    conn.close()
    flash('Report generated successfully!', 'success')
    return redirect(url_for('admin_dashboard'))

@app.route('/admin/all_customers')
def view_all_customers():
    """View all customers with their loan statistics"""
    if 'admin_id' not in session:
        return redirect(url_for('admin_login'))
    
    conn = get_db_connection()
    
    customers = conn.execute('''
        SELECT c.*, 
               COUNT(l.loan_id) as total_loans,
               SUM(CASE WHEN l.status = 'Approved' THEN l.principal_amount ELSE 0 END) as total_approved_amount,
               AVG(CASE WHEN l.status = 'Approved' THEN l.principal_amount ELSE NULL END) as avg_loan_amount
        FROM customers c 
        LEFT JOIN loans l ON c.customer_id = l.customer_id 
        GROUP BY c.customer_id
        ORDER BY c.registration_date DESC
    ''').fetchall()
    
    conn.close()
    
    return render_template('all_customers.html', customers=customers)

@app.route('/admin/overdue_payments')
def overdue_payments_detailed():
    """Detailed view of overdue payments"""
    if 'admin_id' not in session:
        return redirect(url_for('admin_login'))
    
    conn = get_db_connection()
    today = datetime.now().strftime("%Y-%m-%d")
    
    overdue_payments = conn.execute('''
        SELECT p.*, c.name, c.email, c.phone, l.loan_type, l.principal_amount,
               (julianday(?) - julianday(p.due_date)) as days_overdue
        FROM payments p
        JOIN loans l ON p.loan_id = l.loan_id
        JOIN customers c ON l.customer_id = c.customer_id
        WHERE p.due_date < ? AND p.status = "Pending"
        ORDER BY p.due_date ASC
    ''', (today, today)).fetchall()
    
    conn.close()
    
    return render_template('overdue_payments.html', overdue_payments=overdue_payments)

@app.route('/customer/profile')
def customer_profile():
    """Customer profile page"""
    if 'customer_id' not in session:
        return redirect(url_for('customer_login'))
    
    customer_id = session['customer_id']
    conn = get_db_connection()
    customer = conn.execute(
        'SELECT * FROM customers WHERE customer_id = ?', (customer_id,)
    ).fetchone()
    conn.close()
    
    return render_template('customer_profile.html', customer=customer)

@app.route('/logout')
def logout():
    session.clear()
    flash('You have been logged out.', 'info')
    return redirect(url_for('index'))

if __name__ == '__main__':
    init_db()
    app.run(debug=True)
