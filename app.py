# app.py - Updated with attendance and leave management
from flask import Flask, render_template, request, redirect, url_for, flash, session, jsonify
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime, date, timedelta
from sqlalchemy import func, and_, or_
from config import Config
from models import db, User, Student, Teacher, Course, Contact, Feedback, Attendance, Leave

def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)
    db.init_app(app)
    with app.app_context():
        db.create_all()
        
        # Create default admin account if it doesn't exist
        admin_user = User.query.filter_by(username='admin').first()
        if not admin_user:
            admin_user = User(
                username='admin',
                email='admin@school.com',
                password_hash=generate_password_hash('admin123'),
                role='admin'
            )
            db.session.add(admin_user)
            db.session.commit()
            print("Default admin account created:")
            print("Username: admin")
            print("Password: admin123")
            print("Please change the password after first login!")

    # Routes
    @app.route('/')
    def index():
        return render_template('index.html')

    @app.route('/register', methods=['GET', 'POST'])
    def register():
        if request.method == 'POST':
            username = request.form['username'].strip()
            email = request.form['email'].strip().lower()
            password = request.form['password']
            role = request.form.get('role', 'student')
            if not username or not email or not password:
                flash('All fields are required.', 'danger')
                return redirect(url_for('register'))
            if User.query.filter((User.username == username) | (User.email == email)).first():
                flash('Username or email already exists.', 'warning')
                return redirect(url_for('register'))
            user = User(username=username, email=email, password_hash=generate_password_hash(password), role=role)
            db.session.add(user)
            db.session.commit()
            flash('Registration successful. Please login.', 'success')
            return redirect(url_for('login'))
        return render_template('register.html')

    @app.route('/login', methods=['GET', 'POST'])
    def login():
        if request.method == 'POST':
            username = request.form['username'].strip()
            password = request.form['password']
            user = User.query.filter_by(username=username).first()
            if user and check_password_hash(user.password_hash, password):
                session['user_id'] = user.id
                session['username'] = user.username
                session['role'] = user.role
                flash('Logged in successfully.', 'success')
                return redirect(url_for('dashboard'))
            else:
                flash('Invalid credentials.', 'danger')
        return render_template('login.html')

    @app.route('/logout')
    def logout():
        session.clear()
        flash('Logged out.', 'info')
        return redirect(url_for('index'))

    def login_required(func):
        from functools import wraps
        @wraps(func)
        def wrapper(*args, **kwargs):
            if 'user_id' not in session:
                flash('Please log in first.', 'warning')
                return redirect(url_for('login'))
            return func(*args, **kwargs)
        return wrapper

    def admin_required(func):
        from functools import wraps
        @wraps(func)
        def wrapper(*args, **kwargs):
            if 'user_id' not in session:
                flash('Please log in first.', 'warning')
                return redirect(url_for('login'))
            if session.get('role') != 'admin':
                flash('Admin access required.', 'danger')
                return redirect(url_for('dashboard'))
            return func(*args, **kwargs)
        return wrapper

    @app.route('/dashboard')
    @login_required
    def dashboard():
        # Redirect to appropriate dashboard based on role
        if session.get('role') == 'admin':
            return redirect(url_for('admin_dashboard'))
        else:
            return redirect(url_for('user_dashboard'))

    @app.route('/admin/dashboard')
    @admin_required
    def admin_dashboard():
        # Counts for admin dashboard
        counts = {
            'students': Student.query.count(),
            'teachers': Teacher.query.count(),
            'courses': Course.query.count(),
            'today_attendance': Attendance.query.filter_by(date=date.today()).count(),
            'pending_leaves': Leave.query.filter_by(status='pending').count()
        }
        
        # Recent attendance records
        recent_attendance = Attendance.query.join(Student).order_by(
            Attendance.date.desc(), Student.name
        ).limit(5).all()
        
        # Pending leave applications
        pending_leaves = Leave.query.join(User).filter(
            Leave.status == 'pending'
        ).order_by(Leave.applied_at.desc()).limit(5).all()
        
        return render_template('admin_dashboard.html', 
                             counts=counts,
                             recent_attendance=recent_attendance,
                             pending_leaves=pending_leaves)

    @app.route('/user/dashboard')
    @login_required
    def user_dashboard():
        user_id = session.get('user_id')
        
        # Calculate attendance percentage for this month
        today = date.today()
        first_day = today.replace(day=1)
        
        # For students, get their attendance
        if session.get('role') == 'student':
            # Get student record (assuming username matches student name for simplicity)
            student = Student.query.filter_by(name=session.get('username')).first()
            if student:
                total_days = (today - first_day).days + 1
                present_days = Attendance.query.filter(
                    Attendance.student_id == student.id,
                    Attendance.date >= first_day,
                    Attendance.date <= today,
                    Attendance.status == 'present'
                ).count()
                
                attendance_percentage = round((present_days / total_days) * 100) if total_days > 0 else 0
                
                # Get recent attendance
                recent_attendance = Attendance.query.filter_by(
                    student_id=student.id
                ).order_by(Attendance.date.desc()).limit(5).all()
            else:
                attendance_percentage = 0
                recent_attendance = []
        else:
            attendance_percentage = 100  # Default for teachers/admin
            recent_attendance = []
        
        # Get leave statistics
        leaves_taken = Leave.query.filter_by(
            user_id=user_id, 
            status='approved'
        ).count()
        
        pending_leaves = Leave.query.filter_by(
            user_id=user_id, 
            status='pending'
        ).count()
        
        # Get recent leaves
        recent_leaves = Leave.query.filter_by(
            user_id=user_id
        ).order_by(Leave.applied_at.desc()).limit(5).all()
        
        # Prepare data for chart (last 6 months)
        attendance_data = []
        attendance_labels = []
        
        for i in range(5, -1, -1):
            month = today.month - i
            year = today.year
            if month <= 0:
                month += 12
                year -= 1
            
            # For students
            if session.get('role') == 'student' and student:
                month_days = Attendance.query.filter(
                    Attendance.student_id == student.id,
                    func.year(Attendance.date) == year,
                    func.month(Attendance.date) == month,
                    Attendance.status == 'present'
                ).count()
                
                attendance_data.append(month_days)
                attendance_labels.append(f"{year}-{month:02d}")
        
        user_stats = {
            'attendance_percentage': attendance_percentage,
            'leaves_taken': leaves_taken,
            'pending_leaves': pending_leaves,
            'upcoming_events': 0  # Placeholder for future feature
        }
        
        return render_template('user_dashboard.html', 
                             user_stats=user_stats,
                             recent_attendance=recent_attendance,
                             recent_leaves=recent_leaves,
                             attendance_data=attendance_data,
                             attendance_labels=attendance_labels)

    # Students
    @app.route('/students', methods=['GET', 'POST'])
    @login_required
    def students():
        if request.method == 'POST':
            name = request.form['name'].strip()
            age = request.form['age']
            class_name = request.form['class_name'].strip()
            if not name or not age or not class_name:
                flash('All fields required.', 'danger')
                return redirect(url_for('students'))
            s = Student(name=name, age=int(age), class_name=class_name)
            db.session.add(s)
            db.session.commit()
            flash('Student added.', 'success')
            return redirect(url_for('students'))
        items = Student.query.order_by(Student.id.desc()).all()
        return render_template('students.html', students=items)

    @app.route('/students/delete/<int:item_id>', methods=['POST'])
    @login_required
    def delete_student(item_id):
        s = Student.query.get_or_404(item_id)
        db.session.delete(s)
        db.session.commit()
        flash('Student deleted.', 'info')
        return redirect(url_for('students'))

    # Teachers
    @app.route('/teachers', methods=['GET', 'POST'])
    @login_required
    def teachers():
        if request.method == 'POST':
            name = request.form['name'].strip()
            subject = request.form['subject'].strip()
            if not name or not subject:
                flash('All fields required.', 'danger')
                return redirect(url_for('teachers'))
            t = Teacher(name=name, subject=subject)
            db.session.add(t)
            db.session.commit()
            flash('Teacher added.', 'success')
            return redirect(url_for('teachers'))
        items = Teacher.query.order_by(Teacher.id.desc()).all()
        return render_template('teachers.html', teachers=items)

    @app.route('/teachers/delete/<int:item_id>', methods=['POST'])
    @login_required
    def delete_teacher(item_id):
        t = Teacher.query.get_or_404(item_id)
        db.session.delete(t)
        db.session.commit()
        flash('Teacher deleted.', 'info')
        return redirect(url_for('teachers'))

    # Courses
    @app.route('/courses', methods=['GET', 'POST'])
    @login_required
    def courses():
        if request.method == 'POST':
            title = request.form['title'].strip()
            description = request.form.get('description', '').strip()
            if not title:
                flash('Title is required.', 'danger')
                return redirect(url_for('courses'))
            c = Course(title=title, description=description)
            db.session.add(c)
            db.session.commit()
            flash('Course added.', 'success')
            return redirect(url_for('courses'))
        items = Course.query.order_by(Course.id.desc()).all()
        return render_template('courses.html', courses=items)

    @app.route('/courses/delete/<int:item_id>', methods=['POST'])
    @login_required
    def delete_course(item_id):
        c = Course.query.get_or_404(item_id)
        db.session.delete(c)
        db.session.commit()
        flash('Course deleted.', 'info')
        return redirect(url_for('courses'))

    # Contact
    @app.route('/contact', methods=['GET', 'POST'])
    def contact():
        if request.method == 'POST':
            name = request.form['name'].strip()
            email = request.form['email'].strip()
            message = request.form['message'].strip()
            if not name or not email or not message:
                flash('All fields required.', 'danger')
                return redirect(url_for('contact'))
            c = Contact(name=name, email=email, message=message)
            db.session.add(c)
            db.session.commit()
            flash('Message received. Thank you!', 'success')
            return redirect(url_for('contact'))
        return render_template('contact.html')

    # Feedback (optional login)
    @app.route('/feedback', methods=['GET', 'POST'])
    def feedback():
        if request.method == 'POST':
            name = request.form.get('name', '').strip() or None
            message = request.form['message'].strip()
            user_id = session.get('user_id')
            if not message:
                flash('Message required.', 'danger')
                return redirect(url_for('feedback'))
            f = Feedback(user_id=user_id, name=name, message=message)
            db.session.add(f)
            db.session.commit()
            flash('Feedback submitted. Thanks!', 'success')
            return redirect(url_for('feedback'))
        return render_template('feedback.html')

    # New routes for attendance management
    @app.route('/attendance')
    @login_required
    def attendance():
        # Get filter parameters
        filter_date = request.args.get('date', date.today().isoformat())
        filter_class = request.args.get('class', '')
        
        # Base query
        if session.get('role') == 'admin':
            query = Attendance.query.join(Student)
            
            # Apply filters
            if filter_date:
                query = query.filter(Attendance.date == filter_date)
            if filter_class:
                query = query.filter(Student.class_name == filter_class)
                
            attendance_records = query.order_by(Student.name).all()
            
            # Get unique classes for filter dropdown
            classes = db.session.query(Student.class_name).distinct().all()
            classes = [c[0] for c in classes]
            
            return render_template('attendance.html', 
                                 attendance=attendance_records,
                                 classes=classes,
                                 today=date.today().isoformat())
        else:
            # For students, show only their attendance
            student = Student.query.filter_by(name=session.get('username')).first()
            if student:
                query = Attendance.query.filter_by(student_id=student.id)
                
                if filter_date:
                    query = query.filter(Attendance.date == filter_date)
                    
                attendance_records = query.order_by(Attendance.date.desc()).all()
                
                return render_template('attendance.html', 
                                     attendance=attendance_records,
                                     today=date.today().isoformat())
            else:
                flash('Student record not found.', 'warning')
                return redirect(url_for('dashboard'))

    @app.route('/api/students')
    @login_required
    def api_students():
        class_id = request.args.get('class_id')
        if class_id:
            students = Student.query.filter_by(class_name=class_id).all()
            result = [{'id': s.id, 'name': s.name} for s in students]
            return jsonify(result)
        return jsonify([])

    @app.route('/attendance/mark', methods=['POST'])
    @admin_required
    def mark_attendance():
        try:
            attendance_date = request.form.get('date')
            class_name = request.form.get('class_id')
            student_ids = request.form.getlist('student_ids')
            
            for student_id in student_ids:
                status = request.form.get(f'status[{student_id}]', 'present')
                
                # Check if attendance already exists for this student on this date
                existing = Attendance.query.filter_by(
                    student_id=student_id,
                    date=attendance_date
                ).first()
                
                if existing:
                    existing.status = status
                else:
                    attendance = Attendance(
                        student_id=student_id,
                        date=attendance_date,
                        status=status
                    )
                    db.session.add(attendance)
            
            db.session.commit()
            flash('Attendance marked successfully.', 'success')
        except Exception as e:
            db.session.rollback()
            flash(f'Error marking attendance: {str(e)}', 'danger')
        
        return redirect(url_for('attendance'))

    # New routes for leave management
    @app.route('/leave')
    @login_required
    def leave():
        if session.get('role') == 'admin':
            # Admin sees all leave applications
            leaves = Leave.query.join(User).order_by(Leave.applied_at.desc()).all()
            
            # Calculate statistics
            total = Leave.query.count()
            approved = Leave.query.filter_by(status='approved').count()
            pending = Leave.query.filter_by(status='pending').count()
            rejected = Leave.query.filter_by(status='rejected').count()
            
            leave_stats = {
                'total': total,
                'approved': approved,
                'pending': pending,
                'rejected': rejected
            }
            
            return render_template('leave.html', leaves=leaves, leave_stats=leave_stats)
        else:
            # Users see only their own leave applications
            user_id = session.get('user_id')
            leaves = Leave.query.filter_by(user_id=user_id).order_by(Leave.applied_at.desc()).all()
            
            # Calculate personal statistics
            total = len(leaves)
            approved = len([l for l in leaves if l.status == 'approved'])
            pending = len([l for l in leaves if l.status == 'pending'])
            rejected = len([l for l in leaves if l.status == 'rejected'])
            
            leave_stats = {
                'total': total,
                'approved': approved,
                'pending': pending,
                'rejected': rejected
            }
            
            return render_template('leave.html', leaves=leaves, leave_stats=leave_stats)

    @app.route('/leave/apply', methods=['POST'])
    @login_required
    def apply_leave():
        try:
            start_date = request.form.get('start_date')
            end_date = request.form.get('end_date')
            leave_type = request.form.get('leave_type')
            reason = request.form.get('reason')
            user_id = session.get('user_id')
            
            # Validate dates
            if start_date > end_date:
                flash('End date must be after start date.', 'danger')
                return redirect(url_for('leave'))
            
            # Create leave application
            leave = Leave(
                user_id=user_id,
                start_date=start_date,
                end_date=end_date,
                leave_type=leave_type,
                reason=reason,
                status='pending'
            )
            
            db.session.add(leave)
            db.session.commit()
            
            flash('Leave application submitted successfully.', 'success')
        except Exception as e:
            db.session.rollback()
            flash(f'Error applying for leave: {str(e)}', 'danger')
        
        return redirect(url_for('leave'))

    @app.route('/leave/approve/<int:leave_id>', methods=['POST'])
    @admin_required
    def approve_leave(leave_id):
        try:
            leave = Leave.query.get_or_404(leave_id)
            leave.status = 'approved'
            db.session.commit()
            flash('Leave application approved.', 'success')
        except Exception as e:
            db.session.rollback()
            flash(f'Error approving leave: {str(e)}', 'danger')
        
        return redirect(url_for('leave'))

    @app.route('/leave/reject/<int:leave_id>', methods=['POST'])
    @admin_required
    def reject_leave(leave_id):
        try:
            leave = Leave.query.get_or_404(leave_id)
            leave.status = 'rejected'
            db.session.commit()
            flash('Leave application rejected.', 'success')
        except Exception as e:
            db.session.rollback()
            flash(f'Error rejecting leave: {str(e)}', 'danger')
        
        return redirect(url_for('leave'))

    return app

app = create_app()

if __name__ == '__main__':
    app.run(debug=True)