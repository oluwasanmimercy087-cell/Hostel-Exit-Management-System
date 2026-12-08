import sqlite3
from flask import Blueprint, render_template, request, redirect, url_for, flash, session
from werkzeug.security import generate_password_hash, check_password_hash
from app.database import get_db_connection

main = Blueprint('main', __name__)


def clean_name(full_name):
    """If the saved name is actually an email, show a readable name instead."""
    if full_name and '@' in full_name:
        full_name = full_name.split('@')[0]
        full_name = full_name.replace('.', ' ').replace('_', ' ').title()
    return full_name


def login_required(role):
    """Return a redirect if the user isn't logged in with the right role, else None."""
    if 'user_id' not in session or session.get('role') != role:
        return redirect(url_for('main.home'))
    return None


@main.route('/')
def home():
    return render_template('login.html')


@main.route('/login', methods=['POST'])
def login():
    email = request.form['email'].strip().lower()
    password = request.form['password']

    connection = get_db_connection()

    user = connection.execute(
        'SELECT * FROM users WHERE email = ?',
        (email,)
    ).fetchone()

    connection.close()

    if user and check_password_hash(user['password_hash'], password):
        session.clear()
        session['user_id'] = user['id']
        session['role'] = user['role']

        if user['role'] == 'admin':
            return redirect(url_for('main.admin_dashboard'))
        return redirect(url_for('main.student_dashboard'))

    flash('Invalid email or password.')
    return redirect(url_for('main.home'))


@main.route('/register', methods=['GET', 'POST'])
def register():

    if request.method == 'POST':
        full_name = request.form['full_name'].strip()
        matric_number = request.form['matric_number'].strip()
        email = request.form['email'].strip().lower()
        password = request.form['password']

        if len(password) < 8:
            flash('Password must be at least 8 characters long.')
            return redirect(url_for('main.register'))

        if '@' in full_name:
            flash('Please enter your real name, not an email address.')
            return redirect(url_for('main.register'))

        password_hash = generate_password_hash(password)

        connection = get_db_connection()

        try:
            connection.execute("""
                INSERT INTO users
                (full_name, matric_number, email, password_hash, role)
                VALUES (?, ?, ?, ?, 'student')
            """, (full_name, matric_number, email, password_hash))

            connection.commit()
            flash('Registration successful! You can now log in.')

            return redirect(url_for('main.home'))

        except sqlite3.IntegrityError:
            flash('This email or matric number is already registered.')

        finally:
            connection.close()

    return render_template('register.html')


@main.route('/exit-request', methods=['GET', 'POST'])
def exit_request():

    denied = login_required('student')
    if denied:
        return denied

    if request.method == 'POST':

        destination = request.form['destination']
        reason = request.form['reason']
        departure = request.form['departure']
        expected_return = request.form['return']

        if expected_return <= departure:
            flash('Your return date must be after your departure date.')
            return redirect(url_for('main.exit_request'))

        connection = get_db_connection()

        connection.execute("""
            INSERT INTO exit_requests
            (user_id, destination, reason, departure, expected_return)
            VALUES (?, ?, ?, ?, ?)
        """, (
            session['user_id'],
            destination,
            reason,
            departure,
            expected_return
        ))

        connection.commit()
        connection.close()

        flash('Your exit request has been submitted successfully!')
        return redirect(url_for('main.student_dashboard'))

    return render_template('exit_request.html')


@main.route('/request-history')
def request_history():

    denied = login_required('student')
    if denied:
        return denied

    connection = get_db_connection()

    requests = connection.execute("""
        SELECT * FROM exit_requests
        WHERE user_id = ?
        ORDER BY created_at DESC, id DESC
    """, (session['user_id'],)).fetchall()

    connection.close()

    return render_template('request_history.html', requests=requests)


@main.route('/student/dashboard')
def student_dashboard():

    denied = login_required('student')
    if denied:
        return denied

    connection = get_db_connection()

    user = connection.execute(
        'SELECT full_name FROM users WHERE id = ?',
        (session['user_id'],)
    ).fetchone()

    connection.close()

    if user is None:
        session.clear()
        return redirect(url_for('main.home'))

    return render_template(
        'student_dashboard.html',
        full_name=clean_name(user['full_name'])
    )


@main.route('/student/profile')
def student_profile():

    denied = login_required('student')
    if denied:
        return denied

    connection = get_db_connection()

    user = connection.execute(
        'SELECT full_name, matric_number, email, role FROM users WHERE id = ?',
        (session['user_id'],)
    ).fetchone()

    connection.close()

    if user is None:
        session.clear()
        return redirect(url_for('main.home'))

    user = dict(user)
    user['full_name'] = clean_name(user['full_name'])

    return render_template('student_profile.html', user=user)


@main.route('/admin/dashboard')
def admin_dashboard():

    denied = login_required('admin')
    if denied:
        return denied

    return render_template('admin_dashboard.html')


@main.route('/admin/requests')
def admin_requests():

    denied = login_required('admin')
    if denied:
        return denied

    connection = get_db_connection()

    requests = connection.execute("""
        SELECT exit_requests.*, users.full_name, users.matric_number
        FROM exit_requests
        JOIN users ON exit_requests.user_id = users.id
        ORDER BY exit_requests.created_at DESC, exit_requests.id DESC
    """).fetchall()

    connection.close()

    return render_template('admin_requests.html', requests=requests)


@main.route('/admin/update-request/<int:request_id>', methods=['POST'])
def update_request(request_id):

    denied = login_required('admin')
    if denied:
        return denied

    status = request.form['status']
    admin_reason = request.form.get('admin_reason', '')

    if status not in ['Approved', 'Rejected']:
        flash('Invalid request status.')
        return redirect(url_for('main.admin_requests'))

    connection = get_db_connection()

    connection.execute("""
        UPDATE exit_requests
        SET status = ?, admin_reason = ?
        WHERE id = ?
    """, (status, admin_reason, request_id))

    connection.commit()
    connection.close()

    flash('Request updated successfully.')

    return redirect(url_for('main.admin_requests'))


@main.route('/admin/record-times/<int:request_id>', methods=['POST'])
def record_times(request_id):

    denied = login_required('admin')
    if denied:
        return denied

    actual_departure = request.form.get('actual_departure') or None
    actual_return = request.form.get('actual_return') or None

    connection = get_db_connection()

    result = connection.execute("""
        UPDATE exit_requests
        SET actual_departure = COALESCE(?, actual_departure),
            actual_return    = COALESCE(?, actual_return)
        WHERE id = ? AND status = 'Approved'
    """, (actual_departure, actual_return, request_id))

    updated = result.rowcount

    connection.commit()
    connection.close()

    if updated == 0:
        flash('Request not found or not approved.')
    else:
        flash('Actual times recorded successfully.')

    return redirect(url_for('main.admin_requests'))


@main.route('/logout')
def logout():

    session.clear()

    flash('You have been logged out successfully.')

    return redirect(url_for('main.home'))
