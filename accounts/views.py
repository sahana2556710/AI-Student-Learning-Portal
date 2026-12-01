from django.shortcuts import render, redirect
from django.contrib import messages
from .models import Student, Note, Assignment, Attendance, Progress

from openai import OpenAI
from groq import Groq

import json
import os

from django.http import HttpResponse
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import UserCreationForm


# Home Page
def home(request):
    return render(request, "home.html")



# Student Registration
def student_register(request):

    if request.method == "POST":

        full_name = request.POST.get("full_name", "").strip()
        usn = request.POST.get("usn", "").strip()
        email = request.POST.get("email", "").strip()
        department = request.POST.get("department", "").strip()
        semester = request.POST.get("semester")
        password = request.POST.get("password", "")

        if not all([full_name, usn, email, department, semester, password]):
            messages.error(request, "Please fill all fields.")
            return redirect("student_register")

        if Student.objects.filter(email=email).exists():
            messages.error(request, "Email already registered.")
            return redirect("student_register")

        if Student.objects.filter(usn=usn).exists():
            messages.error(request, "USN already registered.")
            return redirect("student_register")

        try:
            Student.objects.create(
                full_name=full_name,
                usn=usn,
                email=email,
                department=department,
                semester=int(semester),
                password=password
            )

            messages.success(
                request,
                "Registration successful! Please login."
            )

            return redirect("student_login")

        except (ValueError, TypeError):
            messages.error(request, "Please enter a valid semester.")
            return redirect("student_register")

    return render(request, "register.html")


# Student Login
def student_login(request):

    if request.method == "POST":

        email = request.POST.get("email")
        password = request.POST.get("password")

        try:
            student = Student.objects.get(
                email=email,
                password=password
            )

            # Clear any previous teacher session
            request.session.flush()

            # Create fresh student session
            request.session["student_id"] = student.id
            request.session["student_name"] = student.full_name

            return redirect("student_dashboard")

        except Student.DoesNotExist:

            messages.error(
                request,
                "Invalid email or password."
            )

    return render(
        request,
        "login.html"
    )

# Student Dashboard
def student_dashboard(request):

    if "student_id" not in request.session:
        return redirect("student_login")

    name = request.session.get("student_name")

    return render(
        request,
        "dashboard.html",
        {
            "name": name
        }
    )

# Student Logout
def student_logout(request):

    request.session.flush()

    return redirect("student_login")


# AI Chatbot
def chatbot(request):

    answer = None

    if request.method == "POST":

        question = request.POST.get("question")

        if question:

            try:

                print("CHATBOT REQUEST RECEIVED")
                print("QUESTION:", question)

                client = Groq()

                response = client.chat.completions.create(

                    model="openai/gpt-oss-20b",

                    messages=[
                        {
                            "role": "user",
                            "content": f"""
You are a simple AI tutor for college students.

Answer the student's question in very simple
and easy-to-understand English.

Follow these rules:

1. Keep the answer short and clear.
2. Use simple English.
3. Explain difficult terms in easy words.
4. Use small examples when helpful.
5. Use bullet points or numbered points.
6. Do not give unnecessary information.
7. Do not give very long tables.
8. Avoid advanced technical language unless necessary.
9. For academic questions, give an exam-friendly answer.
10. Give only the information needed to understand
the question.
11. At the end, give a short "In simple words" line.
12. Do not make the answer unnecessarily long.

Student's question:

{question}
"""
                        }
                    ]
                )

                answer = (
                    response
                    .choices[0]
                    .message
                    .content
                )

                print("CHATBOT RESPONSE RECEIVED")

            except Exception as e:

                print(
                    "CHATBOT ERROR:",
                    repr(e)
                )

                answer = (
                    "Sorry, something went wrong. "
                    "Please try again."
                )

        else:

            answer = (
                "Please enter a question."
            )

    return render(
        request,
        "chatbot.html",
        {
            "answer": answer
        }
    )



# Study Materials
def study_materials(request):

    student_id = request.session.get("student_id")
    teacher_id = request.session.get("teacher_id")

    # Allow only logged-in students or teachers
    if not student_id and not teacher_id:
        return redirect("student_login")

    # Identify teacher
    is_teacher = bool(teacher_id and not student_id)

    # Handle PDF upload
    if request.method == "POST":

        if not is_teacher:
            return redirect(request.path)

        title = request.POST.get("title", "").strip()
        subject = request.POST.get("subject", "").strip()
        description = request.POST.get("description", "").strip()
        uploaded_file = request.FILES.get("file")

        if not title or not subject or not uploaded_file:
            messages.error(request, "Please fill all required fields.")
            return redirect(request.path)

        if not uploaded_file.name.lower().endswith(".pdf"):
            messages.error(request, "Only PDF files are allowed.")
            return redirect(request.path)

        Note.objects.create(
            title=title,
            subject=subject,
            description=description,
            file=uploaded_file
        )

        messages.success(
            request,
            "Study materials uploaded successfully!"
        )

        return redirect(request.path)

    # Display uploaded notes
    notes = Note.objects.all().order_by("-uploaded_at")

    return render(
        request,
        "study_materials.html",
        {
            "notes": notes,
            "is_teacher": is_teacher,
        }
    )



# AI Quiz Generator
def quiz(request):

    # Teachers should not access the student AI quiz
    if "teacher_id" in request.session:
        return redirect("teacher_dashboard")

    # Only logged-in students can access
    if "student_id" not in request.session:
        return redirect("student_login")

    student_id = request.session.get("student_id")
    teacher_id = request.session.get("teacher_id")

    # Allow both students and teachers
    if not student_id and not teacher_id:
        return redirect("student_login")

    is_teacher = bool(teacher_id and not student_id)

    quiz_data = None
    error = None
    score = None
    submitted = False

    if request.method == "POST":

        # Submit Quiz
        if request.POST.get("action") == "submit_quiz":

            quiz_data = request.session.get("quiz_data")

            if not quiz_data:
                error = (
                    "Quiz session expired. "
                    "Please generate a new quiz."
                )

            else:
                score = 0
                submitted = True

                for index, question in enumerate(
                    quiz_data["questions"], start=1
                ):
                    selected_answer = request.POST.get(
                        f"question_{index}"
                    )

                    correct_answer = question["answer"]

                    if selected_answer == correct_answer:
                        score += 1

                # Save progress only for students
                if student_id:
                    try:
                        student = Student.objects.get(id=student_id)

                        topic = request.session.get(
                            "quiz_topic", "Quiz"
                        )

                        Progress.objects.create(
                            student=student,
                            topic=topic,
                            score=score,
                            total_questions=len(
                                quiz_data["questions"]
                            )
                        )

                    except Student.DoesNotExist:
                        error = "Student account not found."

        # Generate New Quiz
        else:
            topic = request.POST.get("topic")

            if not topic:
                error = "Please enter a topic."

            else:
                try:
                    client = Groq()

                    response = client.chat.completions.create(
                        model="openai/gpt-oss-20b",
                        messages=[
                            {
                                "role": "user",
                                "content": f"""
Create exactly 5 multiple-choice questions
for a college student on this topic:

{topic}

Return ONLY valid JSON.

Use exactly this structure:

{{
    "questions": [
        {{
            "question": "Question text",
            "options": [
                "Option A",
                "Option B",
                "Option C",
                "Option D"
            ],
            "answer": "Option A"
        }}
    ]
}}

The answer must be exactly one of the
four options.

Do not use markdown.
Do not use code blocks.
Do not write anything except JSON.
"""
                            }
                        ]
                    )

                    output = (
                        response.choices[0].message.content
                    )

                    if not output:
                        raise ValueError(
                            "AI returned an empty response."
                        )

                    output = output.strip()

                    if output.startswith("```json"):
                        output = output[7:]
                    elif output.startswith("```"):
                        output = output[3:]

                    if output.endswith("```"):
                        output = output[:-3]

                    output = output.strip()

                    quiz_data = json.loads(output)

                    if "questions" not in quiz_data:
                        raise ValueError(
                            "The AI response does not contain questions."
                        )

                    if len(quiz_data["questions"]) != 5:
                        raise ValueError(
                            "The AI did not generate exactly 5 questions."
                        )

                    # Save quiz data and topic
                    request.session["quiz_data"] = quiz_data
                    request.session["quiz_topic"] = topic

                except Exception as e:
                    print("QUIZ ERROR:", repr(e))
                    error = "Quiz Error: " + str(e)

    return render(
        request,
        "quiz.html",
        {
            "quiz_data": quiz_data,
            "error": error,
            "score": score,
            "submitted": submitted,
            "is_teacher": is_teacher
        }
    )



# PDF Question Answering
def pdf_qa(request):

    answer = None
    error = None

    if request.method == "POST":

        pdf_file = request.FILES.get("pdf_file")
        question = request.POST.get("question")

        if not pdf_file:

            error = "Please select a PDF file."

        elif not question:

            error = "Please enter a question."

        elif not pdf_file.name.lower().endswith(".pdf"):

            error = "Please upload a PDF file only."

        else:

            try:

                from pypdf import PdfReader

                # Read PDF
                reader = PdfReader(pdf_file)

                text = ""

                for page in reader.pages:

                    page_text = page.extract_text()

                    if page_text:

                        text += page_text + "\n"

                if not text.strip():

                    error = (
                        "Could not extract text from this PDF."
                    )

                else:

                    # Keep the text within a reasonable size
                    text = text[:20000]

                    # Send PDF content and question to Groq AI
                    client = Groq()

                    response = client.chat.completions.create(

                        model="openai/gpt-oss-20b",

                        messages=[
                            {
                                "role": "user",
                                "content": f"""
You are an AI tutor.

Answer the student's question using ONLY the information
provided from the PDF below.

Keep the answer simple, clear and easy to understand.

PDF CONTENT:
{text}

STUDENT QUESTION:
{question}

Give a short and useful answer.
"""
                            }
                        ]
                    )

                    answer = (
                        response
                        .choices[0]
                        .message
                        .content
                    )

            except Exception as e:

                error = f"Error: {str(e)}"

    return render(
        request,
        "pdf_qa.html",
        {
            "answer": answer,
            "error": error,
        }
    )



# Assignment Submission
def assignment(request):

    message = None
    error = None

    student_id = request.session.get("student_id")
    teacher_id = request.session.get("teacher_id")

    # Allow both students and teachers
    if not student_id and not teacher_id:
        return redirect("student_login")

    # Teacher can view submitted assignments
    if teacher_id:
        assignments = Assignment.objects.all().order_by("-submitted_at")

        return render(
            request,
            "assignment.html",
            {
                "assignments": assignments,
                "is_teacher": True,
            }
        )

    # Student assignment submission
    if request.method == "POST":

        title = request.POST.get("title")
        assignment_file = request.FILES.get("assignment_file")

        if not title:
            error = "Please enter the assignment title."

        elif not assignment_file:
            error = "Please select an assignment file."

        else:
            try:
                student = Student.objects.get(id=student_id)

                Assignment.objects.create(
                    student=student,
                    title=title,
                    file=assignment_file
                )

                message = "Assignment submitted successfully! 🎉"

            except Student.DoesNotExist:
                error = "Student account not found."

            except Exception as e:
                error = f"Error: {str(e)}"

    assignments = Assignment.objects.filter(
        student_id=student_id
    ).order_by("-submitted_at")

    return render(
        request,
        "assignment.html",
        {
            "message": message,
            "error": error,
            "assignments": assignments,
            "is_teacher": False,
        }
    )


# Attendance
def attendance(request):

    from django.utils import timezone

    student_id = request.session.get("student_id")
    teacher_id = request.session.get("teacher_id")

    message = None
    today = timezone.localdate()

    # Teacher Attendance Management
    if teacher_id:

        # Mark attendance
        if request.method == "POST":
            selected_student_id = request.POST.get("student_id")
            status = request.POST.get("status")

            if status not in ["Present", "Absent"]:
                message = "Please select a valid attendance status."

            else:
                try:
                    selected_student = Student.objects.get(
                        id=selected_student_id
                    )

                    record = Attendance.objects.filter(
                        student=selected_student,
                        date=today
                    ).first()

                    if record:
                        record.status = status
                        record.save()
                        message = "Attendance updated successfully!"

                    else:
                        Attendance.objects.create(
                            student=selected_student,
                            status=status
                        )
                        message = "Attendance marked successfully!"

                except (Student.DoesNotExist, ValueError, TypeError):
                    message = "Invalid student selected."

        students = Student.objects.all().order_by("full_name")

        attendance_records = Attendance.objects.select_related(
            "student"
        ).all().order_by("-date")

        is_teacher = True

    # Student Attendance View
    elif student_id:

        try:
            student = Student.objects.get(id=student_id)

        except Student.DoesNotExist:
            request.session.flush()
            return redirect("student_login")

        attendance_records = Attendance.objects.filter(
            student=student
        ).order_by("-date")

        students = None
        is_teacher = False

    else:
        return redirect("student_login")

    present_count = attendance_records.filter(
        status="Present"
    ).count()

    absent_count = attendance_records.filter(
        status="Absent"
    ).count()

    return render(request, "attendance.html", {
        "attendance_records": attendance_records,
        "present_count": present_count,
        "absent_count": absent_count,
        "is_teacher": is_teacher,
        "students": students,
        "message": message,
    })

# Certificate Generation
from django.utils import timezone

def certificate(request):

    student_id = request.session.get("student_id")
    teacher_id = request.session.get("teacher_id")

    # TEACHER LOGIN
    if teacher_id:

        students = Student.objects.all().order_by("full_name")

        selected_student = None
        course = ""

        if request.method == "POST":
            selected_student_id = request.POST.get("student_id")
            course = request.POST.get("course", "")

            try:
                selected_student = Student.objects.get(
                    id=selected_student_id
                )
            except (Student.DoesNotExist, ValueError, TypeError):
                selected_student = None

        return render(request, "certificate.html", {
            "students": students,
            "student": selected_student,
            "course": course,
            "date": timezone.localdate(),
            "is_teacher": True,
        })

    # STUDENT LOGIN
    elif student_id:

        try:
            student = Student.objects.get(id=student_id)

        except Student.DoesNotExist:
            request.session.flush()
            return redirect("student_login")

        course = request.GET.get("course", "")

        return render(request, "certificate.html", {
            "student": student,
            "course": course,
            "date": timezone.localdate(),
            "is_teacher": False,
        })

    # NOT LOGGED IN
    else:
        return redirect("student_login")

# Leaderboard
def leaderboard(request):
    if "student_id" not in request.session:
        return redirect("student_login")

    students = Student.objects.all()
    leaderboard_data = []

    for student in students:
        records = Progress.objects.filter(student=student)

        total_score = sum(item.score for item in records)
        total_questions = sum(
            item.total_questions for item in records
        )

        if total_questions > 0:
            leaderboard_data.append({
                "name": student.full_name,
                "total_score": total_score,
                "total_questions": total_questions,
                "percentage": round(
                    total_score / total_questions * 100, 1
                ),
            })

    leaderboard_data.sort(
        key=lambda item: item["total_score"],
        reverse=True
    )

    for rank, item in enumerate(leaderboard_data, start=1):
        item["rank"] = rank

    return render(
        request,
        "leaderboard.html",
        {"leaderboard": leaderboard_data}
    )
# Teacher Login
from django.contrib.auth.hashers import check_password, make_password
from .models import Teacher


# Teacher Login
def teacher_login(request):
    error = None

    if request.method == "POST":
        email = request.POST.get("email")
        password = request.POST.get("password")

        try:
            teacher = Teacher.objects.get(email=email)

            if check_password(password, teacher.password):

                # Clear previous student or teacher session
                request.session.flush()

                # Create fresh teacher session
                request.session["teacher_id"] = teacher.id
                request.session["teacher_name"] = teacher.full_name

                return redirect("teacher_dashboard")

            else:
                error = "Invalid email or password."

        except Teacher.DoesNotExist:
            error = "Invalid email or password."

    return render(
        request,
        "teacher_login.html",
        {"error": error}
    )


# Teacher Dashboard
def teacher_dashboard(request):

    if "teacher_id" not in request.session:
        return redirect("teacher_login")

    students = Student.objects.all()

    return render(
        request,
        "teacher_dashboard.html",
        {
            "students": students
        }
    )



def my_progress(request):
    if "student_id" not in request.session:
        return redirect("student_login")

    student = Student.objects.get(
        id=request.session["student_id"]
    )

    progress = Progress.objects.filter(
        student=student
    ).order_by("-completed_at")

    total_quizzes = progress.count()

    total_score = sum(p.score for p in progress)
    total_questions = sum(p.total_questions for p in progress)

    percentage = (
        round((total_score / total_questions) * 100, 2)
        if total_questions > 0 else 0
    )

    return render(request, "my_progress.html", {
        "name": student.full_name,
        "progress": progress,
        "total_quizzes": total_quizzes,
        "percentage": percentage,
    })
# Student and Teacher Progress
def progress(request):

    student_id = request.session.get("student_id")
    teacher_id = request.session.get("teacher_id")

    if teacher_id:
        progress_records = Progress.objects.select_related(
            "student"
        ).all().order_by("-completed_at")

        is_teacher = True

    elif student_id:
        try:
            student = Student.objects.get(id=student_id)
        except Student.DoesNotExist:
            request.session.flush()
            return redirect("student_login")

        progress_records = Progress.objects.filter(
            student=student
        ).order_by("-completed_at")

        is_teacher = False

    else:
        return redirect("student_login")

    total_quizzes = progress_records.count()
    total_score = sum(item.score for item in progress_records)
    total_questions = sum(
        item.total_questions for item in progress_records
    )

    average_percentage = (
        round((total_score / total_questions) * 100, 1)
        if total_questions > 0 else 0
    )

    return render(request, "progress.html", {
        "progress_records": progress_records,
        "total_quizzes": total_quizzes,
        "total_score": total_score,
        "total_questions": total_questions,
        "average_percentage": average_percentage,
        "is_teacher": is_teacher,
    })


def promote_students(request):

    if "teacher_id" not in request.session:
        return redirect("teacher_login")

    students = Student.objects.all().order_by("semester", "full_name")
    message = None

    if request.method == "POST":

        selected_ids = request.POST.getlist("student_ids")

        if not selected_ids:
            message = "Please select at least one student."

        else:
            selected_students = Student.objects.filter(
                id__in=selected_ids,
                semester__lt=8
            )

            promoted_count = 0

            for student in selected_students:
                student.semester += 1
                student.save(update_fields=["semester"])
                promoted_count += 1

            message = f"{promoted_count} student(s) promoted successfully!"

            if promoted_count == 0:
                message = "No eligible students selected for promotion."

        students = Student.objects.all().order_by(
            "semester", "full_name"
        )

    return render(request, "promote_students.html", {
        "students": students,
        "message": message,
    })
import secrets
from django.middleware.csrf import get_token


def create_live_admin(request):
    if request.method == "GET":
        csrf = get_token(request)
        return HttpResponse(f"""
            <h2>Create Website Admin</h2>
            <form method="POST">
                <input type="hidden" name="csrfmiddlewaretoken" value="{csrf}">
                <input name="setup_token" placeholder="Setup token" required><br><br>
                <input name="username" placeholder="Admin username" required><br><br>
                <input name="email" type="email" placeholder="Email"><br><br>
                <input name="password" type="password" placeholder="Strong password" required><br><br>
                <button type="submit">Create Admin</button>
            </form>
        """)

    expected_token = os.environ.get("ADMIN_SETUP_TOKEN", "")
    supplied_token = request.POST.get("setup_token", "")

    if not expected_token or not secrets.compare_digest(
        supplied_token, expected_token
    ):
        return HttpResponse("Invalid setup token.", status=403)

    User = get_user_model()
    username = request.POST.get("username", "").strip()
    email = request.POST.get("email", "").strip()
    password = request.POST.get("password", "")

    if not username or not password:
        return HttpResponse("Username and password are required.", status=400)

    if User.objects.filter(username=username).exists():
        return HttpResponse("This username already exists.")

    User.objects.create_superuser(
        username=username,
        email=email,
        password=password
    )

    return HttpResponse("Admin created successfully. Remove this setup page now.")