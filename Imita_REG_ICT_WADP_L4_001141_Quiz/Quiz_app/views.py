import json

from django.contrib import messages
from django.contrib.auth import authenticate, get_user_model, login, logout
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.cache import never_cache

from .forms import (
    LoginForm,
    OptionForm,
    ParticipantAdminForm,
    ParticipantForm,
    QuestionForm,
    QuizAttemptForm,
    QuizBuilderForm,
    QuizForm,
    QuizResponseForm,
    QuizSubmissionForm,
    RegistrationForm,
)
from .models import Option, Participant, Question, Quiz, QuizResponse, QuizSubmission

User = get_user_model()


def register_view(request):
    if request.user.is_authenticated:
        if request.user.is_staff:
            return redirect("admin_dashboard")
        return redirect("dashboard")

    form = RegistrationForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        login(request, user)
        messages.success(request, "Registration successful. Please complete your participant info.")
        return redirect("participant_profile")
    return render(request, "quiz_app/register.html", {"form": form})


def login_view(request):
    if request.user.is_authenticated:
        if request.user.is_staff:
            return redirect("admin_dashboard")
        return redirect("dashboard")

    form = LoginForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        username_or_email = form.cleaned_data["username_or_email"]
        password = form.cleaned_data["password"]

        username = username_or_email
        if "@" in username_or_email:
            user_by_email = User.objects.filter(email__iexact=username_or_email).first()
            if user_by_email:
                username = user_by_email.username

        user = authenticate(request, username=username, password=password)
        if user:
            login(request, user)
            if user.is_staff:
                return redirect("admin_dashboard")
            return redirect("dashboard")
        form.add_error(None, "Invalid credentials.")

    return render(request, "quiz_app/login.html", {"form": form})


@login_required
def logout_view(request):
    logout(request)
    return redirect("login")


@login_required
def participant_profile_view(request):
    participant = Participant.objects.filter(user=request.user).first()
    form = ParticipantForm(request.POST or None, instance=participant)

    if request.method == "POST" and form.is_valid():
        participant_obj = form.save(commit=False)
        participant_obj.user = request.user
        participant_obj.save()
        messages.success(request, "Participant information saved successfully.")
        return redirect("dashboard")

    return render(request, "quiz_app/participant_profile.html", {"form": form})


@never_cache
@login_required
def dashboard_view(request):
    if request.user.is_staff:
        return redirect("admin_dashboard")

    participant = Participant.objects.filter(user=request.user).first()
    quizzes = Quiz.objects.prefetch_related("questions")
    user_submissions = {}

    if participant:
        user_submissions = {
            submission.quiz_id: submission
            for submission in QuizSubmission.objects.filter(participant=participant).select_related(
                "quiz"
            )
        }

    quiz_cards = [
        {
            "quiz": quiz,
            "submission": user_submissions.get(quiz.id),
            "total_questions": quiz.questions.count(),
        }
        for quiz in quizzes
    ]

    context = {
        "participant": participant,
        "quiz_cards": quiz_cards,
    }
    return render(request, "quiz_app/dashboard.html", context)


@never_cache
@login_required
def take_quiz_view(request, quiz_id):
    participant = Participant.objects.filter(user=request.user).first()
    if not participant:
        messages.warning(request, "Please complete your participant profile before attempting a quiz.")
        return redirect("participant_profile")

    quiz = get_object_or_404(Quiz.objects.prefetch_related("questions__options"), id=quiz_id)

    existing_submission = QuizSubmission.objects.filter(participant=participant, quiz=quiz).first()
    if existing_submission:
        messages.info(request, "You have already attempted this quiz.")
        return redirect("quiz_result", submission_id=existing_submission.id)

    questions = list(quiz.questions.prefetch_related("options").order_by("?"))
    if not questions:
        messages.warning(request, "No questions found for this quiz.")
        return redirect("dashboard")

    form = QuizAttemptForm(request.POST or None, questions=questions)
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            submission = QuizSubmission.objects.create(
                participant=participant,
                quiz=quiz,
                total_questions=len(questions),
            )

            score = 0
            for question in questions:
                option_id = form.cleaned_data[f"question_{question.id}"]
                selected_option = Option.objects.get(id=option_id, question=question)
                is_correct = selected_option.is_correct
                if is_correct:
                    score += 1

                QuizResponse.objects.create(
                    submission=submission,
                    question=question,
                    selected_option=selected_option,
                    is_correct=is_correct,
                )

            submission.score = score
            submission.save(update_fields=["score"])

        return redirect("quiz_result", submission_id=submission.id)

    context = {
        "quiz": quiz,
        "form": form,
    }
    return render(request, "quiz_app/take_quiz.html", context)


@login_required
def quiz_result_view(request, submission_id):
    submission = get_object_or_404(
        QuizSubmission.objects.select_related("quiz", "participant"),
        id=submission_id,
        participant__user=request.user,
    )

    position = (
        QuizSubmission.objects.filter(quiz=submission.quiz)
        .filter(
            Q(score__gt=submission.score)
            | Q(score=submission.score, submitted_at__lt=submission.submitted_at)
        )
        .count()
        + 1
    )

    total_participants = QuizSubmission.objects.filter(quiz=submission.quiz).count()
    percentage = (
        (submission.score / submission.total_questions) * 100 if submission.total_questions else 0
    )

    top_submissions = (
        QuizSubmission.objects.filter(quiz=submission.quiz)
        .select_related("participant")
        .order_by("-score", "submitted_at")[:10]
    )

    context = {
        "submission": submission,
        "position": position,
        "total_participants": total_participants,
        "percentage": round(percentage, 2),
        "top_submissions": top_submissions,
    }
    return render(request, "quiz_app/quiz_result.html", context)


def _staff_guard(request):
    if request.user.is_staff:
        return None
    messages.error(request, "Only admin users can access this dashboard.")
    return redirect("dashboard")


def _resolve_attr(obj, attr_path):
    value = obj
    for attr in attr_path.split("."):
        value = getattr(value, attr)
    return value


def _build_rows(items, field_map):
    rows = []
    for item in items:
        row_values = []
        for _, field_path in field_map:
            value = _resolve_attr(item, field_path)
            row_values.append(value)
        rows.append({"id": item.id, "values": row_values})
    return rows


def _render_admin_list(request, title, headers, rows, add_url_name, edit_url_name):
    context = {
        "title": title,
        "headers": headers,
        "rows": rows,
        "add_url_name": add_url_name,
        "edit_url_name": edit_url_name,
    }
    return render(request, "quiz_app/admin_list.html", context)


def _render_admin_form(request, title, form, cancel_url_name):
    context = {
        "title": title,
        "form": form,
        "cancel_url_name": cancel_url_name,
    }
    return render(request, "quiz_app/admin_form.html", context)


@login_required
def admin_dashboard_view(request):
    guard = _staff_guard(request)
    if guard:
        return guard

    context = {
        "quiz_count": Quiz.objects.count(),
        "participant_count": Participant.objects.count(),
        "question_count": Question.objects.count(),
        "submission_count": QuizSubmission.objects.count(),
        "response_count": QuizResponse.objects.count(),
        "option_count": Option.objects.count(),
    }
    return render(request, "quiz_app/admin_dashboard.html", context)


@login_required
def admin_quiz_list_view(request):
    guard = _staff_guard(request)
    if guard:
        return guard

    quizzes = Quiz.objects.annotate(question_count=Count("questions")).order_by("-created_at")
    return render(request, "quiz_app/quiz_manage_list.html", {"quizzes": quizzes})


@login_required
def admin_quiz_add_view(request):
    guard = _staff_guard(request)
    if guard:
        return guard

    form = QuizBuilderForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            quiz = Quiz.objects.create(
                title=form.cleaned_data["title"],
                description=form.cleaned_data.get("description", ""),
            )
            for question_item in form.cleaned_data["normalized_questions"]:
                question = Question.objects.create(
                    quiz=quiz,
                    question=question_item["question"],
                )
                for option_item in question_item["options"]:
                    Option.objects.create(
                        question=question,
                        option=option_item["text"],
                        is_correct=option_item["is_correct"],
                    )

        messages.success(request, "Quiz with questions and options created successfully.")
        return redirect("admin_quiz_list")
    return render(request, "quiz_app/quiz_builder.html", {"form": form, "mode": "create"})


@login_required
def admin_quiz_full_edit_view(request, pk):
    guard = _staff_guard(request)
    if guard:
        return guard

    quiz = get_object_or_404(Quiz.objects.prefetch_related("questions__options"), pk=pk)

    if request.method == "POST":
        form = QuizBuilderForm(request.POST)
        if form.is_valid():
            with transaction.atomic():
                quiz.title = form.cleaned_data["title"]
                quiz.description = form.cleaned_data.get("description", "")
                quiz.save(update_fields=["title", "description"])

                quiz.questions.all().delete()
                for question_item in form.cleaned_data["normalized_questions"]:
                    question = Question.objects.create(
                        quiz=quiz,
                        question=question_item["question"],
                    )
                    for option_item in question_item["options"]:
                        Option.objects.create(
                            question=question,
                            option=option_item["text"],
                            is_correct=option_item["is_correct"],
                        )

            messages.success(request, "Quiz updated successfully.")
            return redirect("admin_quiz_list")
    else:
        payload = []
        for question in quiz.questions.all().order_by("id"):
            payload.append(
                {
                    "question": question.question,
                    "options": [
                        {"text": option.option, "is_correct": option.is_correct}
                        for option in question.options.all().order_by("id")
                    ],
                }
            )
        form = QuizBuilderForm(
            initial={
                "title": quiz.title,
                "description": quiz.description,
                "questions_payload": json.dumps(payload),
            }
        )

    return render(
        request,
        "quiz_app/quiz_builder.html",
        {
            "form": form,
            "mode": "edit",
            "quiz": quiz,
        },
    )


@login_required
def admin_quiz_edit_view(request, pk):
    guard = _staff_guard(request)
    if guard:
        return guard

    quiz = get_object_or_404(Quiz, pk=pk)
    form = QuizForm(request.POST or None, instance=quiz)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Quiz updated successfully.")
        return redirect("admin_quiz_list")
    return _render_admin_form(request, "Edit Quiz", form, "admin_quiz_list")


@login_required
def admin_quiz_delete_view(request, pk):
    guard = _staff_guard(request)
    if guard:
        return guard

    quiz = get_object_or_404(Quiz, pk=pk)
    if request.method == "POST":
        quiz.delete()
        messages.success(request, "Quiz removed successfully.")
        return redirect("admin_quiz_list")

    return render(request, "quiz_app/quiz_delete_confirm.html", {"quiz": quiz})


@login_required
def admin_question_list_view(request):
    guard = _staff_guard(request)
    if guard:
        return guard

    field_map = [("ID", "id"), ("Quiz", "quiz.title"), ("Question", "question")]
    items = Question.objects.select_related("quiz").all().order_by("quiz__title", "id")
    rows = _build_rows(items, field_map)
    headers = [header for header, _ in field_map]
    return _render_admin_list(
        request, "Manage Questions", headers, rows, "admin_question_add", "admin_question_edit"
    )


@login_required
def admin_question_add_view(request):
    guard = _staff_guard(request)
    if guard:
        return guard

    form = QuestionForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Question added successfully.")
        return redirect("admin_question_list")
    return _render_admin_form(request, "Add Question", form, "admin_question_list")


@login_required
def admin_question_edit_view(request, pk):
    guard = _staff_guard(request)
    if guard:
        return guard

    question = get_object_or_404(Question, pk=pk)
    form = QuestionForm(request.POST or None, instance=question)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Question updated successfully.")
        return redirect("admin_question_list")
    return _render_admin_form(request, "Edit Question", form, "admin_question_list")


@login_required
def admin_option_list_view(request):
    guard = _staff_guard(request)
    if guard:
        return guard

    field_map = [
        ("ID", "id"),
        ("Quiz", "question.quiz.title"),
        ("Question", "question.question"),
        ("Option", "option"),
        ("Correct", "is_correct"),
    ]
    items = Option.objects.select_related("question__quiz").all().order_by("question__quiz__title")
    rows = _build_rows(items, field_map)
    headers = [header for header, _ in field_map]
    return _render_admin_list(
        request, "Manage Options", headers, rows, "admin_option_add", "admin_option_edit"
    )


@login_required
def admin_option_add_view(request):
    guard = _staff_guard(request)
    if guard:
        return guard

    form = OptionForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Option added successfully.")
        return redirect("admin_option_list")
    return _render_admin_form(request, "Add Option", form, "admin_option_list")


@login_required
def admin_option_edit_view(request, pk):
    guard = _staff_guard(request)
    if guard:
        return guard

    option = get_object_or_404(Option, pk=pk)
    form = OptionForm(request.POST or None, instance=option)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Option updated successfully.")
        return redirect("admin_option_list")
    return _render_admin_form(request, "Edit Option", form, "admin_option_list")


@login_required
def admin_participant_list_view(request):
    guard = _staff_guard(request)
    if guard:
        return guard

    field_map = [
        ("ID", "id"),
        ("User", "user.username"),
        ("Name", "name"),
        ("Class", "class_name"),
        ("Institution", "institution"),
    ]
    items = Participant.objects.select_related("user").all().order_by("name")
    rows = _build_rows(items, field_map)
    headers = [header for header, _ in field_map]
    return _render_admin_list(
        request,
        "Manage Participants",
        headers,
        rows,
        "admin_participant_add",
        "admin_participant_edit",
    )


@login_required
def admin_participant_add_view(request):
    guard = _staff_guard(request)
    if guard:
        return guard

    form = ParticipantAdminForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Participant added successfully.")
        return redirect("admin_participant_list")
    return _render_admin_form(request, "Add Participant", form, "admin_participant_list")


@login_required
def admin_participant_edit_view(request, pk):
    guard = _staff_guard(request)
    if guard:
        return guard

    participant = get_object_or_404(Participant, pk=pk)
    form = ParticipantAdminForm(request.POST or None, instance=participant)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Participant updated successfully.")
        return redirect("admin_participant_list")
    return _render_admin_form(request, "Edit Participant", form, "admin_participant_list")


@login_required
def admin_submission_list_view(request):
    guard = _staff_guard(request)
    if guard:
        return guard

    field_map = [
        ("ID", "id"),
        ("Participant", "participant.name"),
        ("Quiz", "quiz.title"),
        ("Score", "score"),
        ("Total", "total_questions"),
    ]
    items = QuizSubmission.objects.select_related("participant", "quiz").all().order_by(
        "-submitted_at"
    )
    rows = _build_rows(items, field_map)
    headers = [header for header, _ in field_map]
    return _render_admin_list(
        request,
        "Manage Quiz Submissions",
        headers,
        rows,
        "admin_submission_add",
        "admin_submission_edit",
    )


@login_required
def admin_submission_add_view(request):
    guard = _staff_guard(request)
    if guard:
        return guard

    form = QuizSubmissionForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Quiz submission added successfully.")
        return redirect("admin_submission_list")
    return _render_admin_form(request, "Add Quiz Submission", form, "admin_submission_list")


@login_required
def admin_submission_edit_view(request, pk):
    guard = _staff_guard(request)
    if guard:
        return guard

    submission = get_object_or_404(QuizSubmission, pk=pk)
    form = QuizSubmissionForm(request.POST or None, instance=submission)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Quiz submission updated successfully.")
        return redirect("admin_submission_list")
    return _render_admin_form(request, "Edit Quiz Submission", form, "admin_submission_list")


@login_required
def admin_response_list_view(request):
    guard = _staff_guard(request)
    if guard:
        return guard

    field_map = [
        ("ID", "id"),
        ("Submission", "submission.id"),
        ("Question", "question.question"),
        ("Selected Option", "selected_option.option"),
        ("Correct", "is_correct"),
    ]
    items = QuizResponse.objects.select_related("submission", "question", "selected_option").all()
    rows = _build_rows(items, field_map)
    headers = [header for header, _ in field_map]
    return _render_admin_list(
        request, "Manage Quiz Responses", headers, rows, "admin_response_add", "admin_response_edit"
    )


@login_required
def admin_response_add_view(request):
    guard = _staff_guard(request)
    if guard:
        return guard

    form = QuizResponseForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Quiz response added successfully.")
        return redirect("admin_response_list")
    return _render_admin_form(request, "Add Quiz Response", form, "admin_response_list")


@login_required
def admin_response_edit_view(request, pk):
    guard = _staff_guard(request)
    if guard:
        return guard

    response = get_object_or_404(QuizResponse, pk=pk)
    form = QuizResponseForm(request.POST or None, instance=response)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Quiz response updated successfully.")
        return redirect("admin_response_list")
    return _render_admin_form(request, "Edit Quiz Response", form, "admin_response_list")
