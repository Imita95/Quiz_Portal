from django.urls import path

from . import views

urlpatterns = [
    path("", views.dashboard_view, name="dashboard"),
    path("register/", views.register_view, name="register"),
    path("login/", views.login_view, name="login"),
    path("logout/", views.logout_view, name="logout"),
    path("participant-profile/", views.participant_profile_view, name="participant_profile"),
    path("quiz/<int:quiz_id>/", views.take_quiz_view, name="take_quiz"),
    path("result/<int:submission_id>/", views.quiz_result_view, name="quiz_result"),
    path("admin-dashboard/", views.admin_dashboard_view, name="admin_dashboard"),
    path("admin-dashboard/quizzes/", views.admin_quiz_list_view, name="admin_quiz_list"),
    path("admin-dashboard/quizzes/add/", views.admin_quiz_add_view, name="admin_quiz_add"),
    path(
        "admin-dashboard/quizzes/<int:pk>/full-edit/",
        views.admin_quiz_full_edit_view,
        name="admin_quiz_full_edit",
    ),
    path(
        "admin-dashboard/quizzes/<int:pk>/edit/",
        views.admin_quiz_edit_view,
        name="admin_quiz_edit",
    ),
    path(
        "admin-dashboard/quizzes/<int:pk>/delete/",
        views.admin_quiz_delete_view,
        name="admin_quiz_delete",
    ),
    path(
        "admin-dashboard/questions/",
        views.admin_question_list_view,
        name="admin_question_list",
    ),
    path(
        "admin-dashboard/questions/add/",
        views.admin_question_add_view,
        name="admin_question_add",
    ),
    path(
        "admin-dashboard/questions/<int:pk>/edit/",
        views.admin_question_edit_view,
        name="admin_question_edit",
    ),
    path("admin-dashboard/options/", views.admin_option_list_view, name="admin_option_list"),
    path("admin-dashboard/options/add/", views.admin_option_add_view, name="admin_option_add"),
    path(
        "admin-dashboard/options/<int:pk>/edit/",
        views.admin_option_edit_view,
        name="admin_option_edit",
    ),
    path(
        "admin-dashboard/participants/",
        views.admin_participant_list_view,
        name="admin_participant_list",
    ),
    path(
        "admin-dashboard/participants/add/",
        views.admin_participant_add_view,
        name="admin_participant_add",
    ),
    path(
        "admin-dashboard/participants/<int:pk>/edit/",
        views.admin_participant_edit_view,
        name="admin_participant_edit",
    ),
    path(
        "admin-dashboard/submissions/",
        views.admin_submission_list_view,
        name="admin_submission_list",
    ),
    path(
        "admin-dashboard/submissions/add/",
        views.admin_submission_add_view,
        name="admin_submission_add",
    ),
    path(
        "admin-dashboard/submissions/<int:pk>/edit/",
        views.admin_submission_edit_view,
        name="admin_submission_edit",
    ),
    path(
        "admin-dashboard/responses/",
        views.admin_response_list_view,
        name="admin_response_list",
    ),
    path(
        "admin-dashboard/responses/add/",
        views.admin_response_add_view,
        name="admin_response_add",
    ),
    path(
        "admin-dashboard/responses/<int:pk>/edit/",
        views.admin_response_edit_view,
        name="admin_response_edit",
    ),
]
