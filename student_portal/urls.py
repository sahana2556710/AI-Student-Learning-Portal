
from django.contrib import admin
from django.urls import path
from django.conf import settings
from django.conf.urls.static import static

from accounts.views import (
    home,
    student_register,
    student_login,
    student_dashboard,
    student_logout,
    chatbot,
    study_materials,
    quiz,
    pdf_qa,
    assignment,
    attendance,
    progress,
    certificate,
    leaderboard,
    teacher_login,
    teacher_dashboard,
    promote_students,
    create_live_admin,
)

urlpatterns = [
    # Admin
    path('admin/', admin.site.urls),
    path('create-live-admin/', create_live_admin),

    # Home
    path('', home, name='home'),

    # Student Registration and Login
    path('register/', student_register, name='student_register'),
    path('login/', student_login, name='student_login'),

    # Teacher Login and Dashboard
    path('teacher-login/', teacher_login, name='teacher_login'),
    path('teacher-dashboard/', teacher_dashboard, name='teacher_dashboard'),

    # Semester Promotion
    path('promote-students/', promote_students, name='promote_students'),

    # Student Dashboard and Logout
    path('dashboard/', student_dashboard, name='student_dashboard'),
    path('logout/', student_logout, name='student_logout'),

    # AI Features
    path('chatbot/', chatbot, name='chatbot'),
    path('study-materials/', study_materials, name='study_materials'),
    path('quiz/', quiz, name='quiz'),
    path('pdf-qa/', pdf_qa, name='pdf_qa'),

    # Student Activities
    path('assignment/', assignment, name='assignment'),
    path('attendance/', attendance, name='attendance'),
    path('progress/', progress, name='progress'),

    # Certificate and Leaderboard
    path('certificate/', certificate, name='certificate'),
    path('leaderboard/', leaderboard, name='leaderboard'),
]

# Serve uploaded files during development
if settings.DEBUG:
    urlpatterns += static(
        settings.MEDIA_URL,
        document_root=settings.MEDIA_ROOT
    )
