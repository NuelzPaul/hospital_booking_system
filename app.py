from flask import (
    Flask,
    render_template,
    request,
    redirect,
    flash,
    url_for
)

from flask_sqlalchemy import SQLAlchemy

from flask_login import (
    LoginManager,
    UserMixin,
    login_user,
    logout_user,
    login_required,
    current_user
)

from werkzeug.security import (
    generate_password_hash,
    check_password_hash
)

from werkzeug.utils import secure_filename

from flask_mail import Mail, Message

from datetime import datetime, timedelta

import os



# ======================
# APP CONFIGURATION
# ======================

app = Flask(__name__)

app.config['SECRET_KEY'] = 'hospital_secret_key'

app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///database.db'

app.config['UPLOAD_FOLDER'] = 'static/uploads/doctors'

app.config['MAIL_SERVER'] = 'smtp.gmail.com'

app.config['MAIL_PORT'] = 587

app.config['MAIL_USE_TLS'] = True

app.config['MAIL_USERNAME'] = 'YOUR_EMAIL@gmail.com'

app.config['MAIL_PASSWORD'] = 'YOUR_APP_PASSWORD'


db = SQLAlchemy(app)

mail = Mail(app)

login_manager = LoginManager()

login_manager.init_app(app)

login_manager.login_view = 'login'



# ======================
# DATABASE MODELS
# ======================

class User(UserMixin, db.Model):

    id = db.Column(db.Integer, primary_key=True)

    name = db.Column(db.String(100))

    email = db.Column(db.String(100), unique=True)

    phone = db.Column(db.String(20))

    password = db.Column(db.String(200))


class Hospital(db.Model):

    id = db.Column(db.Integer, primary_key=True)

    name = db.Column(db.String(100))

    location = db.Column(db.String(200))


class Doctor(db.Model):

    id = db.Column(db.Integer, primary_key=True)

    name = db.Column(db.String(100))

    specialization = db.Column(db.String(100))

    photo = db.Column(db.String(200))

    hospital_id = db.Column(
        db.Integer,
        db.ForeignKey('hospital.id')
    )


class Appointment(db.Model):

    id = db.Column(db.Integer, primary_key=True)

    patient_id = db.Column(db.Integer)

    doctor_id = db.Column(db.Integer)

    appointment_time = db.Column(db.String(20))



# ======================
# LOGIN MANAGER
# ======================

@login_manager.user_loader
def load_user(user_id):

    return User.query.get(int(user_id))



# ======================
# CREATE DATABASE
# ======================

with app.app_context():

    db.create_all()



# ======================
# GENERATE TIME SLOTS
# ======================

def generate_slots(doctor_id):

    start_time = datetime.strptime("08:00", "%H:%M")

    end_time = datetime.strptime("16:00", "%H:%M")

    slots = []

    current = start_time

    while current < end_time:

        slots.append(current.strftime("%H:%M"))

        current += timedelta(minutes=6)

    booked = Appointment.query.filter_by(
        doctor_id=doctor_id
    ).all()

    booked_slots = [
        appointment.appointment_time
        for appointment in booked
    ]

    available_slots = [
        slot for slot in slots
        if slot not in booked_slots
    ]

    return available_slots



# ======================
# HOME PAGE
# ======================

@app.route('/')
def home():

    return render_template('index.html')



# ======================
# REGISTER
# ======================

@app.route('/register', methods=['GET', 'POST'])
def register():

    if request.method == 'POST':

        name = request.form['name']

        email = request.form['email']

        phone = request.form['phone']

        password = generate_password_hash(
            request.form['password']
        )

        user = User(
            name=name,
            email=email,
            phone=phone,
            password=password
        )

        db.session.add(user)

        db.session.commit()

        flash('Registration successful')

        return redirect('/login')

    return render_template('register.html')



# ======================
# LOGIN
# ======================

@app.route('/login', methods=['GET', 'POST'])
def login():

    if request.method == 'POST':

        email = request.form['email']

        password = request.form['password']

        user = User.query.filter_by(
            email=email
        ).first()

        if user and check_password_hash(
            user.password,
            password
        ):

            login_user(user)

            flash('Login successful')

            return redirect('/hospitals')

        flash('Invalid email or password')

    return render_template('login.html')



# ======================
# LOGOUT
# ======================

@app.route('/logout')
@login_required
def logout():

    logout_user()

    return redirect('/')



# ======================
# HOSPITALS PAGE
# ======================

@app.route('/hospitals')
@login_required
def hospitals():

    hospitals = Hospital.query.all()

    return render_template(
        'hospitals.html',
        hospitals=hospitals
    )



# ======================
# DOCTORS PAGE
# ======================

@app.route('/doctors/<int:hospital_id>')
@login_required
def doctors(hospital_id):

    hospital = Hospital.query.get_or_404(hospital_id)

    doctors = Doctor.query.filter_by(
        hospital_id=hospital_id
    ).all()

    return render_template(
        'doctors.html',
        doctors=doctors,
        hospital=hospital
    )



# ======================
# BOOK APPOINTMENT
# ======================

@app.route('/book/<int:doctor_id>', methods=['GET', 'POST'])
@login_required
def book(doctor_id):

    doctor = Doctor.query.get_or_404(doctor_id)

    available_slots = generate_slots(doctor_id)

    if request.method == 'POST':

        selected_time = request.form['appointment_time']

        existing = Appointment.query.filter_by(
            doctor_id=doctor_id,
            appointment_time=selected_time
        ).first()

        if existing:

            flash('This slot is already booked')

            return redirect(
                url_for(
                    'book',
                    doctor_id=doctor_id
                )
            )

        appointment = Appointment(
            patient_id=current_user.id,
            doctor_id=doctor.id,
            appointment_time=selected_time
        )

        db.session.add(appointment)

        db.session.commit()

        patient = User.query.get(current_user.id)

        msg = Message(
            'Appointment Confirmation',
            sender=app.config['MAIL_USERNAME'],
            recipients=[patient.email]
        )

        msg.body = f'''
Hello {patient.name},

Your appointment has been booked successfully.

Doctor: {doctor.name}

Time: {selected_time}

Please arrive 10 minutes earlier.

Thank you.
'''

        mail.send(msg)

        flash('Appointment booked successfully')

        return redirect('/my_appointments')

    return render_template(
        'book.html',
        doctor=doctor,
        slots=available_slots
    )



# ======================
# MY APPOINTMENTS
# ======================

@app.route('/my_appointments')
@login_required
def my_appointments():

    appointments = Appointment.query.filter_by(
        patient_id=current_user.id
    ).all()

    return render_template(
        'my_appointments.html',
        appointments=appointments
    )



# ======================
# ADMIN DASHBOARD
# ======================

@app.route('/admin', methods=['GET', 'POST'])
def admin():

    hospitals = Hospital.query.all()

    doctors = Doctor.query.all()

    return render_template(
        'admin.html',
        hospitals=hospitals,
        doctors=doctors
    )



# ======================
# ADD HOSPITAL
# ======================

@app.route('/add_hospital', methods=['POST'])
def add_hospital():

    name = request.form['name']

    location = request.form['location']

    hospital = Hospital(
        name=name,
        location=location
    )

    db.session.add(hospital)

    db.session.commit()

    flash('Hospital added successfully')

    return redirect('/admin')



# ======================
# ADD DOCTOR
# ======================

@app.route('/add_doctor', methods=['POST'])
def add_doctor():

    name = request.form['name']

    specialization = request.form['specialization']

    hospital_id = request.form['hospital_id']

    photo = request.files['photo']

    filename = secure_filename(photo.filename)

    photo.save(
        os.path.join(
            app.config['UPLOAD_FOLDER'],
            filename
        )
    )

    doctor = Doctor(
        name=name,
        specialization=specialization,
        hospital_id=hospital_id,
        photo=filename
    )

    db.session.add(doctor)

    db.session.commit()

    flash('Doctor added successfully')

    return redirect('/admin')



# ======================
# DELETE DOCTOR
# ======================

@app.route('/delete_doctor/<int:doctor_id>')
def delete_doctor(doctor_id):

    doctor = Doctor.query.get_or_404(doctor_id)

    try:

        if doctor.photo:

            image_path = os.path.join(
                app.config['UPLOAD_FOLDER'],
                doctor.photo
            )

            if os.path.exists(image_path):

                os.remove(image_path)

        db.session.delete(doctor)

        db.session.commit()

        flash('Doctor deleted successfully')

    except Exception as e:

        db.session.rollback()

        return f"Error deleting doctor: {e}"

    return redirect('/admin')



# ======================
# REMINDER EMAILS
# ======================

def send_reminders():

    appointments = Appointment.query.all()

    current_time = datetime.now()

    for appointment in appointments:

        try:

            appointment_datetime = datetime.strptime(
                appointment.appointment_time,
                "%H:%M"
            )

            difference = (
                appointment_datetime.hour * 60
                + appointment_datetime.minute
            ) - (
                current_time.hour * 60
                + current_time.minute
            )

            if difference == 30:

                patient = User.query.get(
                    appointment.patient_id
                )

                doctor = Doctor.query.get(
                    appointment.doctor_id
                )

                msg = Message(
                    'Appointment Reminder',
                    sender=app.config['MAIL_USERNAME'],
                    recipients=[patient.email]
                )

                msg.body = f'''
Reminder:

You have an appointment in 30 minutes.

Doctor:
{doctor.name}

Time:
{appointment.appointment_time}
'''

                mail.send(msg)

        except:

            pass



# ======================
# RUN REMINDERS
# ======================

@app.route('/run_reminders')
def run_reminders():

    send_reminders()

    return "Reminder emails sent"



# ======================
# RUN APPLICATION
# ======================

if __name__ == '__main__':

    app.run(debug=True)