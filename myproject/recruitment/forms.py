from django import forms

class MultipleFileInput(forms.FileInput):
    allow_multiple_selected = True

from django.contrib.auth.forms import UserCreationForm, AuthenticationForm, PasswordChangeForm
from django.contrib.auth.models import User
from .models import (
    RecruiterProfile, Job, Candidate, Interview, RecruiterNote, StandaloneATSCheck
)


class RecruiterRegistrationForm(UserCreationForm):
    email = forms.EmailField(required=True, widget=forms.EmailInput(attrs={
        'class': 'form-control', 'placeholder': 'Email address'
    }))
    first_name = forms.CharField(max_length=100, required=True, widget=forms.TextInput(attrs={
        'class': 'form-control', 'placeholder': 'First name'
    }))
    last_name = forms.CharField(max_length=100, required=True, widget=forms.TextInput(attrs={
        'class': 'form-control', 'placeholder': 'Last name'
    }))
    company_name = forms.CharField(max_length=200, required=False, widget=forms.TextInput(attrs={
        'class': 'form-control', 'placeholder': 'Company name'
    }))
    designation = forms.CharField(max_length=100, required=False, widget=forms.TextInput(attrs={
        'class': 'form-control', 'placeholder': 'Designation'
    }))
    phone = forms.CharField(max_length=20, required=False, widget=forms.TextInput(attrs={
        'class': 'form-control', 'placeholder': 'Phone number'
    }))

    class Meta:
        model = User
        fields = ['username', 'first_name', 'last_name', 'email', 'password1', 'password2']

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['username'].widget.attrs.update({'class': 'form-control', 'placeholder': 'Username'})
        self.fields['password1'].widget.attrs.update({'class': 'form-control', 'placeholder': 'Password'})
        self.fields['password2'].widget.attrs.update({'class': 'form-control', 'placeholder': 'Confirm password'})


class RecruiterLoginForm(AuthenticationForm):
    username = forms.CharField(widget=forms.TextInput(attrs={
        'class': 'form-control', 'placeholder': 'Username'
    }))
    password = forms.CharField(widget=forms.PasswordInput(attrs={
        'class': 'form-control', 'placeholder': 'Password'
    }))


class JobForm(forms.ModelForm):
    class Meta:
        model = Job
        fields = [
            'title', 'department', 'description', 'required_skills', 'preferred_skills',
            'min_experience', 'max_experience', 'required_education', 'location',
            'employment_type', 'vacancies', 'status', 'application_deadline'
        ]
        widgets = {
            'title': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. Senior Python Developer'}),
            'department': forms.TextInput(attrs={'class': 'form-control'}),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 6}),
            'required_skills': forms.Textarea(attrs={
                'class': 'form-control', 'rows': 2,
                'placeholder': 'Python, Django, REST API, SQL (comma-separated)'
            }),
            'preferred_skills': forms.Textarea(attrs={
                'class': 'form-control', 'rows': 2,
                'placeholder': 'AWS, Docker, React (comma-separated)'
            }),
            'min_experience': forms.NumberInput(attrs={'class': 'form-control', 'min': 0}),
            'max_experience': forms.NumberInput(attrs={'class': 'form-control', 'min': 0}),
            'required_education': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. B.Tech / Bachelor in CS'}),
            'location': forms.TextInput(attrs={'class': 'form-control'}),
            'employment_type': forms.Select(attrs={'class': 'form-select'}),
            'vacancies': forms.NumberInput(attrs={'class': 'form-control', 'min': 1}),
            'status': forms.Select(attrs={'class': 'form-select'}),
            'application_deadline': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
        }


class ResumeUploadForm(forms.Form):
    job = forms.ModelChoiceField(
        queryset=Job.objects.none(),
        required=False,
        empty_label="— Select Job (optional) —",
        widget=forms.Select(attrs={'class': 'form-select'})
    )
    resumes = forms.FileField(
        widget=forms.FileInput(attrs={
            'class': 'form-control',
            'accept': '.pdf,.docx,.doc',
        }),
        help_text="PDF or DOCX, max 10 MB each"
    )

    def __init__(self, user=None, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if user:
            self.fields['job'].queryset = Job.objects.filter(recruiter=user, status='active')


class MultipleResumeUploadForm(forms.Form):
    job = forms.ModelChoiceField(
        queryset=Job.objects.none(),
        required=True,
        empty_label="— Select Job —",
        widget=forms.Select(attrs={'class': 'form-select'})
    )
    resumes = forms.FileField(
        widget=MultipleFileInput(attrs={
            'class': 'form-control',
            'accept': '.pdf,.docx,.doc',
            'multiple': True,
        }),
        help_text="Select one or more PDF/DOCX files"
    )

    def __init__(self, user=None, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if user:
            self.fields['job'].queryset = Job.objects.filter(recruiter=user)


class ATSCheckForm(forms.Form):
    resume = forms.FileField(
        widget=forms.FileInput(attrs={
            'class': 'form-control',
            'accept': '.pdf,.docx,.doc',
        }),
        help_text="Upload PDF or DOCX resume"
    )
    job_title = forms.CharField(
        max_length=200, required=False,
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Optional: Job title for match analysis'})
    )
    job_description = forms.CharField(
        required=False,
        widget=forms.Textarea(attrs={
            'class': 'form-control', 'rows': 5,
            'placeholder': 'Optional: Paste job description to also compute job-match score'
        })
    )
    required_skills = forms.CharField(
        required=False,
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': 'Optional: Required skills (comma-separated)'
        })
    )


class CandidateEditForm(forms.ModelForm):
    class Meta:
        model = Candidate
        fields = [
            'name', 'email', 'phone', 'location', 'skills', 'soft_skills',
            'education', 'experience_years', 'work_experience',
            'previous_companies', 'certifications', 'projects', 'status'
        ]
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control'}),
            'email': forms.EmailInput(attrs={'class': 'form-control'}),
            'phone': forms.TextInput(attrs={'class': 'form-control'}),
            'location': forms.TextInput(attrs={'class': 'form-control'}),
            'skills': forms.Textarea(attrs={'class': 'form-control', 'rows': 2}),
            'soft_skills': forms.Textarea(attrs={'class': 'form-control', 'rows': 2}),
            'education': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
            'experience_years': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.5'}),
            'work_experience': forms.Textarea(attrs={'class': 'form-control', 'rows': 4}),
            'previous_companies': forms.Textarea(attrs={'class': 'form-control', 'rows': 2}),
            'certifications': forms.Textarea(attrs={'class': 'form-control', 'rows': 2}),
            'projects': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
            'status': forms.Select(attrs={'class': 'form-select'}),
        }


class StatusUpdateForm(forms.Form):
    status = forms.ChoiceField(
        choices=Candidate.STATUS_CHOICES,
        widget=forms.Select(attrs={'class': 'form-select'})
    )
    notes = forms.CharField(
        required=False,
        widget=forms.Textarea(attrs={'class': 'form-control', 'rows': 2, 'placeholder': 'Optional notes'})
    )


class InterviewForm(forms.ModelForm):
    class Meta:
        model = Interview
        fields = [
            'candidate', 'job', 'interview_date', 'interview_time',
            'interview_type', 'interviewer_name', 'interviewer_email',
            'location_or_link', 'status', 'notes'
        ]
        widgets = {
            'candidate': forms.Select(attrs={'class': 'form-select'}),
            'job': forms.Select(attrs={'class': 'form-select'}),
            'interview_date': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'interview_time': forms.TimeInput(attrs={'class': 'form-control', 'type': 'time'}),
            'interview_type': forms.Select(attrs={'class': 'form-select'}),
            'interviewer_name': forms.TextInput(attrs={'class': 'form-control'}),
            'interviewer_email': forms.EmailInput(attrs={'class': 'form-control'}),
            'location_or_link': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Meeting link or address'}),
            'status': forms.Select(attrs={'class': 'form-select'}),
            'notes': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
        }

    def __init__(self, user=None, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if user:
            self.fields['candidate'].queryset = Candidate.objects.filter(recruiter=user)
            self.fields['job'].queryset = Job.objects.filter(recruiter=user)


class InterviewFeedbackForm(forms.ModelForm):
    class Meta:
        model = Interview
        fields = ['status', 'feedback', 'rating']
        widgets = {
            'status': forms.Select(attrs={'class': 'form-select'}),
            'feedback': forms.Textarea(attrs={'class': 'form-control', 'rows': 4}),
            'rating': forms.NumberInput(attrs={'class': 'form-control', 'min': 1, 'max': 5}),
        }


class RecruiterNoteForm(forms.ModelForm):
    class Meta:
        model = RecruiterNote
        fields = ['note']
        widgets = {
            'note': forms.Textarea(attrs={'class': 'form-control', 'rows': 3, 'placeholder': 'Add a note...'}),
        }


class ProfileUpdateForm(forms.ModelForm):
    first_name = forms.CharField(max_length=100, widget=forms.TextInput(attrs={'class': 'form-control'}))
    last_name = forms.CharField(max_length=100, widget=forms.TextInput(attrs={'class': 'form-control'}))
    email = forms.EmailField(widget=forms.EmailInput(attrs={'class': 'form-control'}))

    class Meta:
        model = RecruiterProfile
        fields = ['company_name', 'designation', 'phone', 'department', 'bio']
        widgets = {
            'company_name': forms.TextInput(attrs={'class': 'form-control'}),
            'designation': forms.TextInput(attrs={'class': 'form-control'}),
            'phone': forms.TextInput(attrs={'class': 'form-control'}),
            'department': forms.TextInput(attrs={'class': 'form-control'}),
            'bio': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
        }


class CandidateFilterForm(forms.Form):
    q = forms.CharField(required=False, widget=forms.TextInput(attrs={
        'class': 'form-control', 'placeholder': 'Search name, email, skills...'
    }))
    job = forms.ModelChoiceField(
        queryset=Job.objects.none(), required=False,
        empty_label="All Jobs",
        widget=forms.Select(attrs={'class': 'form-select'})
    )
    status = forms.ChoiceField(
        choices=[('', 'All Statuses')] + list(Candidate.STATUS_CHOICES),
        required=False,
        widget=forms.Select(attrs={'class': 'form-select'})
    )
    min_score = forms.FloatField(required=False, widget=forms.NumberInput(attrs={
        'class': 'form-control', 'placeholder': 'Min match score', 'min': 0, 'max': 100
    }))

    def __init__(self, user=None, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if user:
            self.fields['job'].queryset = Job.objects.filter(recruiter=user)
