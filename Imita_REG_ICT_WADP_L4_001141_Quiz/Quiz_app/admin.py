from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import Option, Participant, Question, Quiz, QuizResponse, QuizSubmission, User


class OptionInline(admin.TabularInline):
    model = Option
    extra = 2


class QuestionInline(admin.StackedInline):
    model = Question
    extra = 1


@admin.register(Quiz)
class QuizAdmin(admin.ModelAdmin):
    list_display = ("title", "created_at")
    search_fields = ("title",)
    inlines = [QuestionInline]


@admin.register(Question)
class QuestionAdmin(admin.ModelAdmin):
    list_display = ("id", "quiz", "question")
    search_fields = ("question",)
    list_filter = ("quiz",)
    inlines = [OptionInline]


@admin.register(Option)
class OptionAdmin(admin.ModelAdmin):
    list_display = ("id", "question", "option", "is_correct")
    list_filter = ("is_correct", "question__quiz")
    search_fields = ("option",)


@admin.register(Participant)
class ParticipantAdmin(admin.ModelAdmin):
    list_display = ("name", "user", "class_name", "age", "gender", "institution")
    search_fields = ("name", "user__username", "institution")


@admin.register(QuizSubmission)
class QuizSubmissionAdmin(admin.ModelAdmin):
    list_display = ("participant", "quiz", "score", "total_questions", "submitted_at")
    list_filter = ("quiz",)
    search_fields = ("participant__name", "quiz__title")


@admin.register(QuizResponse)
class QuizResponseAdmin(admin.ModelAdmin):
    list_display = ("submission", "question", "selected_option", "is_correct")
    list_filter = ("is_correct", "question__quiz")


@admin.register(User)
class CustomUserAdmin(UserAdmin):
    pass
