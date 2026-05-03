from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib.auth import authenticate, login, logout
from django.views.decorators.http import require_http_methods
from django.contrib import messages
from django.urls import reverse
from django.http import JsonResponse, FileResponse
from django.db.models import Q, Avg
from datetime import datetime, timedelta
import io
from reportlab.lib.pagesizes import letter
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib import colors
from reportlab.lib.units import inch

from .forms import (AppointmentForm, PrescriptionForm, DoctorAvailabilityForm, 
                   MedicalRecordForm, DoctorRatingForm, PatientProfileForm, DoctorProfileForm)
from .models import (Patient, Doctor, User, Appointment, Prescription, DoctorAvailability, 
                    MedicalRecord, DoctorRating)

def login_view(request):
    if request.user.is_authenticated:
        return redirect('dashboard')
    
    if request.method == 'POST':
        username = request.POST.get('username')
        password = request.POST.get('password')
        user = authenticate(request, username=username, password=password)
        
        if user is not None:
            login(request, user)
            messages.success(request, f'Welcome back, {user.get_full_name() or user.username}!')
            return redirect('dashboard')
        else:
            messages.error(request, 'Invalid username or password.')
    
    return render(request, 'login.html')

def logout_view(request):
    logout(request)
    messages.success(request, 'You have been logged out successfully.')
    return redirect('login')

def register_view(request):
    if request.user.is_authenticated:
        return redirect('dashboard')
    
    if request.method == 'POST':
        username = request.POST.get('username')
        email = request.POST.get('email')
        password = request.POST.get('password')
        password_confirm = request.POST.get('password_confirm')
        user_type = request.POST.get('user_type', 'patient')
        
        if password != password_confirm:
            messages.error(request, 'Passwords do not match.')
            return redirect('register')
        
        if User.objects.filter(username=username).exists():
            messages.error(request, 'Username already exists.')
            return redirect('register')
        
        user = User.objects.create_user(
            username=username,
            email=email,
            password=password,
            is_patient=(user_type == 'patient'),
            is_doctor=(user_type == 'doctor')
        )
        
        if user_type == 'patient':
            Patient.objects.create(user=user, date_of_birth='2000-01-01', blood_group='O+', address='')
        elif user_type == 'doctor':
            Doctor.objects.create(user=user, specialization='General', consultation_fee=50.00, bio='')
        
        messages.success(request, 'Account created successfully! Please log in.')
        return redirect('login')
    
    return render(request, 'register.html')

@login_required(login_url='login')
def dashboard(request):
    is_doctor = getattr(request.user, 'is_doctor', False)
    user_full_name = request.user.get_full_name() or request.user.username
    
    context = {
        'is_doctor': is_doctor,
        'user_full_name': user_full_name,
    }
    
    if is_doctor:
        try:
            doctor = request.user.doctor
            upcoming = doctor.appointments.filter(status__in=['pending', 'confirmed'], appointment_date__gte=datetime.now()).count()
            completed = doctor.appointments.filter(status='completed').count()
            context.update({
                'pending_appointments': upcoming,
                'completed_appointments': completed,
                'average_rating': doctor.get_average_rating(),
            })
        except Doctor.DoesNotExist:
            pass
    else:
        try:
            patient = request.user.patient
            upcoming = patient.appointments.filter(status__in=['pending', 'confirmed'], appointment_date__gte=datetime.now()).count()
            completed = patient.appointments.filter(status='completed').count()
            medical_records = patient.medical_records.count()
            context.update({
                'upcoming_appointments': upcoming,
                'completed_appointments': completed,
                'medical_records_count': medical_records,
            })
        except Patient.DoesNotExist:
            pass

    return render(request, 'dashboard.html', context)

@login_required(login_url='login')
def doctor_list(request):
    """List all doctors with search and filter functionality"""
    doctors = Doctor.objects.all()
    specialization = request.GET.get('specialization', '')
    min_fee = request.GET.get('min_fee', '')
    max_fee = request.GET.get('max_fee', '')
    search = request.GET.get('search', '')
    
    if specialization:
        doctors = doctors.filter(specialization__icontains=specialization)
    if search:
        doctors = doctors.filter(Q(user__first_name__icontains=search) | Q(user__last_name__icontains=search) | Q(specialization__icontains=search))
    if min_fee:
        doctors = doctors.filter(consultation_fee__gte=min_fee)
    if max_fee:
        doctors = doctors.filter(consultation_fee__lte=max_fee)
    
    # Get unique specializations for filter
    specializations = Doctor.objects.values_list('specialization', flat=True).distinct()
    
    context = {
        'doctors': doctors,
        'specializations': specializations,
        'current_specialization': specialization,
    }
    return render(request, 'doctor_list.html', context)

@login_required(login_url='login')
def doctor_detail(request, doctor_id):
    """View doctor details and ratings"""
    doctor = get_object_or_404(Doctor, user_id=doctor_id)
    ratings = doctor.ratings.all()
    average_rating = doctor.get_average_rating()
    total_appointments = doctor.get_total_appointments()
    
    context = {
        'doctor': doctor,
        'ratings': ratings,
        'average_rating': average_rating,
        'total_appointments': total_appointments,
    }
    return render(request, 'doctor_detail.html', context)

@login_required(login_url='login')
def book_appointment(request):
    """Book appointment with doctor"""
    try:
        patient = request.user.patient
    except Patient.DoesNotExist:
        messages.error(request, 'Patient profile not found.')
        return redirect('dashboard')
    
    if request.method == 'POST':
        form = AppointmentForm(request.POST)
        if form.is_valid():
            appointment = form.save(commit=False)
            appointment.patient = patient
            appointment.save()
            messages.success(request, 'Appointment booked successfully!')
            return redirect('appointment_success')
    else:
        form = AppointmentForm()
    
    return render(request, 'bookappointment.html', {'form': form})

def appointment_success(request):
    """Appointment booking success page"""
    return render(request, 'appointmentsuccess.html')

@login_required(login_url='login')
def my_appointments(request):
    """View user's appointments (patient or doctor)"""
    if request.user.is_doctor:
        try:
            doctor = request.user.doctor
            appointments = doctor.appointments.all().order_by('-appointment_date')
        except Doctor.DoesNotExist:
            appointments = []
    else:
        try:
            patient = request.user.patient
            appointments = patient.appointments.all().order_by('-appointment_date')
        except Patient.DoesNotExist:
            appointments = []
    
    status_filter = request.GET.get('status', '')
    if status_filter:
        appointments = appointments.filter(status=status_filter)
    
    context = {
        'appointments': appointments,
        'status_choices': Appointment._meta.get_field('status').choices,
    }
    return render(request, 'my_appointments.html', context)

@login_required(login_url='login')
def cancel_appointment(request, appointment_id):
    """Cancel an appointment"""
    appointment = get_object_or_404(Appointment, id=appointment_id)
    
    if request.user.is_doctor:
        if appointment.doctor.user != request.user:
            messages.error(request, 'Unauthorized')
            return redirect('dashboard')
    else:
        if appointment.patient.user != request.user:
            messages.error(request, 'Unauthorized')
            return redirect('dashboard')
    
    if request.method == 'POST':
        appointment.status = 'cancelled'
        appointment.save()
        messages.success(request, 'Appointment cancelled successfully.')
        return redirect('my_appointments')
    
    return render(request, 'cancel_appointment.html', {'appointment': appointment})

@login_required(login_url='login')
def reschedule_appointment(request, appointment_id):
    """Reschedule an appointment"""
    appointment = get_object_or_404(Appointment, id=appointment_id)
    
    if appointment.patient.user != request.user:
        messages.error(request, 'Unauthorized')
        return redirect('dashboard')
    
    if request.method == 'POST':
        form = AppointmentForm(request.POST, instance=appointment)
        if form.is_valid():
            appointment = form.save(commit=False)
            appointment.status = 'pending'
            appointment.save()
            messages.success(request, 'Appointment rescheduled successfully.')
            return redirect('my_appointments')
    else:
        form = AppointmentForm(instance=appointment)
    
    return render(request, 'reschedule_appointment.html', {'form': form, 'appointment': appointment})

@login_required(login_url='login')
def doctor_dashboard(request):
    """Doctor dashboard with appointments management"""
    if not request.user.is_doctor:
        return redirect('dashboard')
    
    try:
        doctor = request.user.doctor
    except Doctor.DoesNotExist:
        return redirect('dashboard')
    
    appointments = doctor.appointments.order_by('appointment_date')
    pending = appointments.filter(status='pending').count()
    confirmed = appointments.filter(status='confirmed').count()
    completed = appointments.filter(status='completed').count()
    
    context = {
        'appointments': appointments,
        'pending_count': pending,
        'confirmed_count': confirmed,
        'completed_count': completed,
        'doctor': doctor,
    }
    return render(request, 'doctordashboard.html', context)

@login_required(login_url='login')
def confirm_appointment(request, appointment_id):
    """Doctor confirms appointment"""
    if not request.user.is_doctor:
        return redirect('dashboard')
    
    appointment = get_object_or_404(Appointment, id=appointment_id, doctor=request.user.doctor)
    appointment.status = 'confirmed'
    appointment.save()
    messages.success(request, 'Appointment confirmed.')
    return redirect('doctor_dashboard')

@login_required(login_url='login')
def write_prescription(request, appointment_id):
    """Write prescription for completed appointment"""
    if not request.user.is_doctor:
        return redirect('dashboard')

    appointment = get_object_or_404(Appointment, id=appointment_id, doctor=request.user.doctor)

    if request.method == 'POST':
        form = PrescriptionForm(request.POST)
        if form.is_valid():
            prescription = form.save(commit=False)
            prescription.appointment = appointment
            prescription.save()
            
            appointment.status = 'completed'
            appointment.save()
            messages.success(request, 'Prescription created successfully.')
            return redirect('doctor_dashboard')
    else:
        form = PrescriptionForm()

    return render(request, 'writeprescriptions.html', {
        'form': form,
        'appointment': appointment
    })

@login_required(login_url='login')
def download_prescription(request, appointment_id):
    """Download prescription as PDF"""
    appointment = get_object_or_404(Appointment, id=appointment_id)
    
    if appointment.patient.user != request.user and appointment.doctor.user != request.user:
        messages.error(request, 'Unauthorized')
        return redirect('dashboard')
    
    try:
        prescription = appointment.prescription
    except Prescription.DoesNotExist:
        messages.error(request, 'No prescription found for this appointment.')
        return redirect('my_appointments')
    
    # Create PDF
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=letter)
    styles = getSampleStyleSheet()
    story = []
    
    # Title
    title_style = ParagraphStyle('CustomTitle', parent=styles['Heading1'], fontSize=24, textColor=colors.HexColor('#2563eb'))
    story.append(Paragraph("Prescription", title_style))
    story.append(Spacer(1, 0.3*inch))
    
    # Patient and Doctor Info
    info_style = ParagraphStyle('InfoStyle', parent=styles['Normal'], fontSize=10)
    story.append(Paragraph(f"<b>Patient:</b> {appointment.patient.user.get_full_name()}", info_style))
    story.append(Paragraph(f"<b>Doctor:</b> Dr. {appointment.doctor.user.get_full_name()}", info_style))
    story.append(Paragraph(f"<b>Date:</b> {appointment.appointment_date.strftime('%B %d, %Y')}", info_style))
    story.append(Spacer(1, 0.2*inch))
    
    # Prescription Details
    story.append(Paragraph("<b>Medications:</b>", styles['Heading2']))
    story.append(Paragraph(prescription.medicine, info_style))
    story.append(Spacer(1, 0.1*inch))
    
    story.append(Paragraph("<b>Dosage:</b>", styles['Heading2']))
    story.append(Paragraph(prescription.dosage, info_style))
    story.append(Spacer(1, 0.1*inch))
    
    story.append(Paragraph("<b>Instructions:</b>", styles['Heading2']))
    story.append(Paragraph(prescription.instructions, info_style))
    
    doc.build(story)
    buffer.seek(0)
    
    return FileResponse(buffer, as_attachment=True, filename=f'prescription_{appointment_id}.pdf')

@login_required(login_url='login')
def medical_records(request):
    """View medical records"""
    try:
        patient = request.user.patient
    except Patient.DoesNotExist:
        return redirect('dashboard')
    
    records = patient.medical_records.all()
    record_type = request.GET.get('type', '')
    
    if record_type:
        records = records.filter(record_type=record_type)
    
    context = {
        'records': records,
        'record_types': MedicalRecord._meta.get_field('record_type').choices,
    }
    return render(request, 'medical_records.html', context)

@login_required(login_url='login')
def add_medical_record(request):
    """Add new medical record"""
    try:
        patient = request.user.patient
    except Patient.DoesNotExist:
        return redirect('dashboard')
    
    if request.method == 'POST':
        form = MedicalRecordForm(request.POST)
        if form.is_valid():
            record = form.save(commit=False)
            record.patient = patient
            record.save()
            messages.success(request, 'Medical record added successfully.')
            return redirect('medical_records')
    else:
        form = MedicalRecordForm()
    
    return render(request, 'add_medical_record.html', {'form': form})

@login_required(login_url='login')
def rate_doctor(request, appointment_id):
    """Rate doctor after completed appointment"""
    try:
        patient = request.user.patient
    except Patient.DoesNotExist:
        return redirect('dashboard')
    
    appointment = get_object_or_404(Appointment, id=appointment_id, patient=patient, status='completed')
    
    existing_rating = DoctorRating.objects.filter(appointment=appointment).first()
    
    if request.method == 'POST':
        form = DoctorRatingForm(request.POST, instance=existing_rating)
        if form.is_valid():
            rating = form.save(commit=False)
            rating.patient = patient
            rating.doctor = appointment.doctor
            rating.appointment = appointment
            rating.save()
            messages.success(request, 'Thank you for your rating!')
            return redirect('my_appointments')
    else:
        form = DoctorRatingForm(instance=existing_rating)
    
    context = {
        'form': form,
        'appointment': appointment,
        'doctor': appointment.doctor,
    }
    return render(request, 'rate_doctor.html', context)

@login_required(login_url='login')
def patient_profile(request):
    """View and edit patient profile"""
    try:
        patient = request.user.patient
    except Patient.DoesNotExist:
        return redirect('dashboard')
    
    if request.method == 'POST':
        form = PatientProfileForm(request.POST, instance=patient)
        if form.is_valid():
            form.save()
            request.user.first_name = form.cleaned_data.get('first_name', '')
            request.user.last_name = form.cleaned_data.get('last_name', '')
            request.user.email = form.cleaned_data.get('email', '')
            request.user.save()
            messages.success(request, 'Profile updated successfully.')
            return redirect('patient_profile')
    else:
        form = PatientProfileForm(instance=patient, initial={
            'first_name': request.user.first_name,
            'last_name': request.user.last_name,
            'email': request.user.email,
        })
    
    context = {
        'form': form,
        'patient': patient,
    }
    return render(request, 'patient_profile.html', context)

@login_required(login_url='login')
def doctor_profile(request):
    """View and edit doctor profile"""
    if not request.user.is_doctor:
        return redirect('dashboard')
    
    try:
        doctor = request.user.doctor
    except Doctor.DoesNotExist:
        return redirect('dashboard')
    
    if request.method == 'POST':
        form = DoctorProfileForm(request.POST, instance=doctor)
        if form.is_valid():
            form.save()
            request.user.first_name = form.cleaned_data.get('first_name', '')
            request.user.last_name = form.cleaned_data.get('last_name', '')
            request.user.email = form.cleaned_data.get('email', '')
            request.user.save()
            messages.success(request, 'Profile updated successfully.')
            return redirect('doctor_profile')
    else:
        form = DoctorProfileForm(instance=doctor, initial={
            'first_name': request.user.first_name,
            'last_name': request.user.last_name,
            'email': request.user.email,
        })
    
    context = {
        'form': form,
        'doctor': doctor,
    }
    return render(request, 'doctor_profile.html', context)

@login_required(login_url='login')
def set_availability(request):
    """Set doctor availability"""
    if not request.user.is_doctor:
        return redirect('dashboard')
    
    try:
        doctor = request.user.doctor
    except Doctor.DoesNotExist:
        return redirect('dashboard')
    
    availability = doctor.availability.all()
    
    if request.method == 'POST':
        form = DoctorAvailabilityForm(request.POST)
        if form.is_valid():
            avail = form.save(commit=False)
            avail.doctor = doctor
            avail.save()
            messages.success(request, 'Availability updated.')
            return redirect('set_availability')
    else:
        form = DoctorAvailabilityForm()
    
    context = {
        'form': form,
        'availability': availability,
    }
    return render(request, 'set_availability.html', context)

