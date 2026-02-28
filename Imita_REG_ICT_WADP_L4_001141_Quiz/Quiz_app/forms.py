import json

from django import forms
from django.contrib.auth import get_user_model

from .models import Option, Participant, Question, Quiz, QuizResponse, QuizSubmission

User = get_user_model()


class RegistrationForm(forms.ModelForm):
    email = forms.EmailField(required=True)
    password = forms.CharField(widget=forms.PasswordInput)
    confirm_password = forms.CharField(widget=forms.PasswordInput)

    class Meta:
        model = User
        fields = ["username", "email", "password", "confirm_password"]

    def clean_email(self):
        email = self.cleaned_data["email"]
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("This email is already used.")
        return email

    def clean(self):
        cleaned_data = super().clean()
        password = cleaned_data.get("password")
        confirm_password = cleaned_data.get("confirm_password")
        if password and confirm_password and password != confirm_password:
            self.add_error("confirm_password", "Password and confirm password do not match.")
        return cleaned_data

    def save(self, commit=True):
        user = super().save(commit=False)
        user.set_password(self.cleaned_data["password"])
        if commit:
            user.save()
        return user


class LoginForm(forms.Form):
    username_or_email = forms.CharField(label="Username or Email")
    password = forms.CharField(widget=forms.PasswordInput)


class ParticipantForm(forms.ModelForm):
    class Meta:
        model = Participant
        fields = ["name", "class_name", "age", "gender", "institution"]


class QuizAttemptForm(forms.Form):
    def __init__(self, *args, questions=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.questions = list(questions or [])
        for question in self.questions:
            option_choices = [
                (str(option.id), option.option) for option in question.options.all().order_by("?")
            ]
            self.fields[f"question_{question.id}"] = forms.ChoiceField(
                label=question.question,
                choices=option_choices,
                widget=forms.RadioSelect,
            )


class QuizForm(forms.ModelForm):
    class Meta:
        model = Quiz
        fields = ["title", "description"]


class QuestionForm(forms.ModelForm):
    class Meta:
        model = Question
        fields = ["quiz", "question"]


class OptionForm(forms.ModelForm):
    class Meta:
        model = Option
        fields = ["question", "option", "is_correct"]


class ParticipantAdminForm(forms.ModelForm):
    class Meta:
        model = Participant
        fields = ["user", "name", "class_name", "age", "gender", "institution"]


class QuizSubmissionForm(forms.ModelForm):
    class Meta:
        model = QuizSubmission
        fields = ["participant", "quiz", "score", "total_questions"]


class QuizResponseForm(forms.ModelForm):
    class Meta:
        model = QuizResponse
        fields = ["submission", "question", "selected_option", "is_correct"]

    def clean(self):
        cleaned_data = super().clean()
        submission = cleaned_data.get("submission")
        question = cleaned_data.get("question")
        selected_option = cleaned_data.get("selected_option")

        if submission and question and submission.quiz_id != question.quiz_id:
            raise forms.ValidationError("Question must belong to the same quiz as submission.")

        if question and selected_option and selected_option.question_id != question.id:
            raise forms.ValidationError("Selected option must belong to the selected question.")

        return cleaned_data


class QuizBuilderForm(forms.Form):
    title = forms.CharField(max_length=200)
    description = forms.CharField(required=False, widget=forms.Textarea(attrs={"rows": 3}))
    questions_payload = forms.CharField(widget=forms.HiddenInput)

    def clean_questions_payload(self):
        raw_payload = self.cleaned_data.get("questions_payload", "")
        try:
            questions_data = json.loads(raw_payload)
        except json.JSONDecodeError as exc:
            raise forms.ValidationError("Invalid question data payload.") from exc

        if not isinstance(questions_data, list) or not questions_data:
            raise forms.ValidationError("Please add at least one question.")

        normalized_questions = []
        for question_item in questions_data:
            question_text = str(question_item.get("question", "")).strip()
            options = question_item.get("options", [])

            if not question_text:
                raise forms.ValidationError("Each question must have text.")

            if not isinstance(options, list) or len(options) < 2:
                raise forms.ValidationError("Each question must have at least two options.")

            normalized_options = []
            for option_item in options:
                option_text = str(option_item.get("text", "")).strip()
                is_correct = bool(option_item.get("is_correct"))
                if not option_text:
                    raise forms.ValidationError("Option text cannot be empty.")
                normalized_options.append({"text": option_text, "is_correct": is_correct})

            if not any(option["is_correct"] for option in normalized_options):
                raise forms.ValidationError(
                    "Each question must have at least one correct option."
                )

            normalized_questions.append(
                {"question": question_text, "options": normalized_options}
            )

        self.cleaned_data["normalized_questions"] = normalized_questions
        return raw_payload
