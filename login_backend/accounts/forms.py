# accounts/forms.py
from django import forms
from django.contrib.auth.forms import UserCreationForm
from .models import CustomUser, AdminSecretCode


class RegistrationForm(UserCreationForm):
    email = forms.EmailField(
        required=True,
        widget=forms.EmailInput(attrs={
            'placeholder': 'your.regno@cea.ac.in',
            'class': 'input-field',
        })
    )

    full_name = forms.CharField(
        max_length=150,
        required=False,
        widget=forms.TextInput(attrs={
            'placeholder': 'Enter your full name',
            'class': 'input-field',
        })
    )

    department = forms.CharField(
        max_length=100,
        required=False,
        widget=forms.TextInput(attrs={
            'placeholder': 'Enter your department (e.g. CSE, ECE)',
            'class': 'input-field',
        })
    )

    secret_code = forms.CharField(
        required=False,
        widget=forms.TextInput(attrs={
            'placeholder': 'Admin secret code (leave blank if student)',
            'class': 'input-field',
        }),
        help_text="Only enter if registering as Maintenance Admin"
    )

    class Meta:
        model = CustomUser
        fields = ['full_name', 'department', 'email', 'password1', 'password2', 'secret_code', 'profile_picture']

    def clean_email(self):
        email = self.cleaned_data['email'].lower()
        if not email.endswith('@cea.ac.in'):
            raise forms.ValidationError("Only @cea.ac.in emails are allowed.")
        if CustomUser.objects.filter(email=email).exists():
            raise forms.ValidationError("This email is already registered.")
        return email

    def clean_secret_code(self):
        code = self.cleaned_data.get('secret_code')
        if code:  # only validate if provided
            if not AdminSecretCode.objects.filter(code=code, is_used=False).exists():
                raise forms.ValidationError("Invalid or already used secret code.")
        return code

    def save(self, commit=True):
        """
        Basic save that fills CustomUser profile fields.
        Secret-code / role changes are handled in the view AFTER the user is saved,
        to avoid foreign-key issues with AdminSecretCode.used_by.
        """
        user = super().save(commit=False)
        user.full_name = self.cleaned_data['full_name']
        user.department = self.cleaned_data['department']

        if commit:
            user.save()
        return user