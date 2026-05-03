from django.urls import path
from . import views

urlpatterns = [
    path('', views.dashboard, name='dashboard'),
    path('login/', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),
    path('register/', views.register_view, name='register'),
    path('book/', views.book_appointment, name='book_appointment'),
    path('success/', views.appointment_success, name='appointment_success'),
    path('doctors/', views.doctor_list, name='doctor_list'),
    path('doctors/<int:doctor_id>/', views.doctor_detail, name='doctor_detail'),
    path('appointments/', views.my_appointments, name='my_appointments'),
    path('appointments/<int:appointment_id>/cancel/', views.cancel_appointment, name='cancel_appointment'),
    path('appointments/<int:appointment_id>/reschedule/', views.reschedule_appointment, name='reschedule_appointment'),
    path('appointments/<int:appointment_id>/rate/', views.rate_doctor, name='rate_doctor'),
    path('appointments/<int:appointment_id>/prescription/download/', views.download_prescription, name='download_prescription'),
    path('dashboard/doctor/', views.doctor_dashboard, name='doctor_dashboard'),
    path('dashboard/doctor/confirm/<int:appointment_id>/', views.confirm_appointment, name='confirm_appointment'),
    path('prescription/<int:appointment_id>/', views.write_prescription, name='write_prescription'),
    path('medical-records/', views.medical_records, name='medical_records'),
    path('medical-records/add/', views.add_medical_record, name='add_medical_record'),
    path('profile/patient/', views.patient_profile, name='patient_profile'),
    path('profile/doctor/', views.doctor_profile, name='doctor_profile'),
    path('availability/', views.set_availability, name='set_availability'),
]
