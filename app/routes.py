from flask import Blueprint, render_template, request, redirect, url_for, flash, session
from werkzeug.security import  generate_password_hash, check_password_hash
from app.database import get_db_connection
import psycopg

main = Blueprint('main', __name__)
@main.route('/')
def home():
    return render_template('login.html')


@main.route('/login', methods=['POST'])
def login():
    email = request.form['email']
    password = request.form['password']

    connection = get_db_connection()

    user = connection.execute(
        'SELECT * FROM users WHERE email = %s',
        (email,)
    ).fetchone()

    connection.close()

    if user and check_password_hash(user['password_hash'], password):
        session['user_id'] = user['id']
        session['role'] = user['role']

        if user['role'] == 'admin':
            return redirect(url_for('main.admin_dashboard'))
        else:
            return redirect(url_for('main.student_dashboard'))

    flash('Invalid email or password.')
    return redirect(url_for('main.home'))


@main.route('/register', methods=['GET', 'POST'])
def register():

    if request.method == 'POST':
        full_name = request.form['full_name']
        matric_number = request.form['matric_number']
        email = request.form['email']
        password = request.form['password']

        if len(password) < 8:
            flash('Password must be at least 8 characters long.')
            return redirect(url_for('main.register'))

        password_hash = generate_password_hash(password)

        connection = get_db_connection()

        try:
            connection.execute("""
                INSERT INTO users
                (full_name, matric_number, email, password_hash, role)
                VALUES (%s, %s, %s, %s, 'student')
            """, (full_name, matric_number, email, password_hash))

            connection.commit()
            flash('Registration successful! You can now log in.')

            return redirect(url_for('main.home'))

        except psycopg.IntegrityError:
            flash('This email or matric number is already registered.')

        finally:
            connection.close()

    return render_template('register.html')

@main.route('/exit-request', methods=['GET', 'POST'])
def exit_request():

    if 'user_id' not in session:
        return redirect(url_for('main.home'))

    if session.get('role') != 'student':
        return redirect(url_for('main.home'))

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
            VALUES (%s, %s, %s, %s, %s)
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

    if 'user_id' not in session:
        return redirect(url_for('main.home'))

    if session.get('role') != 'student':
        return redirect(url_for('main.home'))

    connection = get_db_connection()

    requests = connection.execute("""
        SELECT * FROM exit_requests
        WHERE user_id = %s
        ORDER BY created_at DESC
    """, (session['user_id'],)).fetchall()

    connection.close()

    return render_template(
        'request_history.html',
        requests=requests
    )

@main.route('/student/dashboard')
def student_dashboard():

    if 'user_id' not in session:
        return redirect(url_for('main.home'))

    if session.get('role') != 'student':
        return redirect(url_for('main.home'))

    connection = get_db_connection()

    user = connection.execute(
        'SELECT full_name FROM users WHERE id = %s',
        (session['user_id'],)
    ).fetchone()

    connection.close()

    return render_template(
        'student_dashboard.html',
        full_name=user['full_name']
    )


@main.route('/student/profile')
def student_profile():
    if 'user_id' not in session:
        return redirect(url_for('main.home'))

    if session.get('role') != 'student':
        return redirect(url_for('main.home'))

    connection = get_db_connection()

    user = connection.execute(
        'SELECT full_name, matric_number, email, role FROM users WHERE id = %s',
        (session['user_id'],)
    ).fetchone()

    connection.close()

    return render_template('student_profile.html', user=user)

@main.route('/admin/dashboard')
def admin_dashboard():
    if 'user_id' not in session:
        return redirect(url_for('main.home'))

    if session.get('role') != 'admin':
        return redirect(url_for('main.home'))

    return render_template('admin_dashboard.html')
@main.route('/create-admin', methods=['GET', 'POST'])
def create_admin():
    if request.method == 'POST':
        full_name = request.form['full_name']
        email = request.form['email']
        password = request.form['password']

        if len(password) < 8:
            flash('Password must be at least 8 characters.')
            return redirect(url_for('main.create_admin'))

        password_hash = generate_password_hash(password)

        connection = get_db_connection()

        connection.execute("""
            INSERT INTO users
            (full_name, email, password_hash, role)
            VALUES (%s, %s, %s, 'admin')
        """, (full_name, email, password_hash))

        connection.commit()
        connection.close()

        return redirect(url_for('main.home'))

    return render_template('create_admin.html')

@main.route('/admin/requests')
def admin_requests():
    if 'user_id' not in session:
        return redirect(url_for('main.home'))

    if session.get('role') != 'admin':
        return redirect(url_for('main.home'))

    connection = get_db_connection()

    requests = connection.execute("""
        SELECT exit_requests.*, users.full_name, users.matric_number
        FROM exit_requests
        JOIN users ON exit_requests.user_id = users.id
        ORDER BY exit_requests.created_at DESC
    """).fetchall()

    connection.close()

    return render_template(
        'admin_requests.html',
        requests=requests
    )

@main.route('/admin/update-request/<int:request_id>', methods=['POST'])
def update_request(request_id):

    if 'user_id' not in session:
        return redirect(url_for('main.home'))

    if session.get('role') != 'admin':
        return redirect(url_for('main.home'))

    status = request.form['status']
    admin_reason = request.form.get('admin_reason', '')

    if status not in ['Approved', 'Rejected']:
        flash('Invalid request status.')
        return redirect(url_for('main.admin_requests'))

    connection = get_db_connection()

    connection.execute("""
        UPDATE exit_requests
        SET status = %s, admin_reason = %s
        WHERE id = %s
    """, (status, admin_reason, request_id))

    connection.commit()
    connection.close()

    flash('Request updated successfully.')

    return redirect(url_for('main.admin_requests'))


@main.route('/admin/record-times/<int:request_id>', methods=['POST'])
def record_times(request_id):

    if 'user_id' not in session or session.get('role') != 'admin':
        return redirect(url_for('main.home'))

    actual_departure = request.form.get('actual_departure', '')
    actual_return = request.form.get('actual_return', '')

    connection = get_db_connection()

    result = connection.execute("""
        UPDATE exit_requests
        SET actual_departure = CASE
                WHEN %s != '' THEN %s ELSE actual_departure
            END,
            actual_return = CASE
                WHEN %s != '' THEN %s ELSE actual_return
            END
        WHERE id = %s AND status = 'Approved'
    """, (
        actual_departure, actual_departure,
        actual_return, actual_return,
        request_id
    ))

    connection.commit()
    connection.close()

    if result.rowcount == 0:
        flash('Request not found or not approved.')
    else:
        flash('Actual times recorded successfully.')

    return redirect(url_for('main.admin_requests'))


@main.route('/logout')
def logout():

    session.clear()

    flash('You have been logged out successfully.')

    return redirect(url_for('main.home'))
