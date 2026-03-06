# accounts/views.py
from django.shortcuts import render, redirect
from django.http import HttpResponse
from django.contrib import messages
from django.views import View
from django.contrib.auth.decorators import login_required
from django.contrib.auth import authenticate, login as auth_login, logout as auth_logout

from .forms import RegistrationForm
from .models import CustomUser, AdminSecretCode, UserRole


def check_email(request):
    """
    HTMX real-time check: returns HTML snippet if email is invalid or taken.
    Called by hx-get on email input.
    """
    email = request.GET.get('email', '').strip().lower()
    
    if not email:
        return HttpResponse("")
    
    if not email.endswith('@cea.ac.in'):
        return HttpResponse(
            '<span class="error">Only @cea.ac.in college emails are allowed.</span>'
        )
    
    if CustomUser.objects.filter(email__iexact=email).exists():
        return HttpResponse(
            '<span class="error">A user with this email already exists.</span>'
        )
    
    return HttpResponse("")  # All good — no error


class SignupView(View):
    """
    Class-based view for registration (supports HTMX partial updates).
    """
    template_name = 'signup.html'  # your template

    def get(self, request):
        form = RegistrationForm()
        return render(request, self.template_name, {'form': form})

    def post(self, request):
        # Include request.FILES so profile_picture is bound and saved
        form = RegistrationForm(request.POST, request.FILES)
        
        if form.is_valid():
            # Create user
            user = form.save(commit=False)
            # Save the user first so that FK references (AdminSecretCode.used_by)
            # have a valid row to point to.
            user.save()

            # Secret code handling (optional admin registration)
            secret_code_input = form.cleaned_data.get('secret_code')
            if secret_code_input:
                try:
                    secret = AdminSecretCode.objects.get(
                        code=secret_code_input,
                        is_used=False
                    )
                    user.role = UserRole.MAINTENANCE
                    user.save(update_fields=["role"])
                    secret.mark_used(user)
                    messages.success(request, "Admin account registered successfully!")
                except AdminSecretCode.DoesNotExist:
                    messages.error(request, "Invalid or already used secret code.")
                    # Continue as normal student
                    messages.info(request, "Continuing as regular student.")
            
            # Optional: auto-login after signup
            auth_login(request, user)
            
            messages.success(request, "Registration successful! Please verify your email (OTP pending).")

            # If called via HTMX, you might later want to respond with a small
            # partial; for now we always do a normal redirect.
            return redirect('home')
        
        else:
            # Invalid form → return partial with errors (HTMX swaps)
            return render(request, self.template_name, {'form': form})


def login_view(request):
    if request.method == 'POST':
        username_or_regno = request.POST.get('username', '').strip().lower()
        password = request.POST.get('password')

        # Determine the correct email to authenticate with:
        # - If input contains '@' → treat as email
        # - Else → treat as registration number (username) and map to email
        email_for_auth = None
        if '@' in username_or_regno:
            email_for_auth = username_or_regno
        else:
            try:
                u = CustomUser.objects.get(username__iexact=username_or_regno)
                email_for_auth = u.email
            except CustomUser.DoesNotExist:
                email_for_auth = None

        user = None
        if email_for_auth:
            user = authenticate(request, username=email_for_auth, password=password)

        if user is not None:
            auth_login(request, user)
            messages.success(request, "Login successful!")

            return redirect('dashboard:home')  # go to dashboard after login
            
        else:
            messages.error(request, "Invalid username/email or password.")
            return render(request, 'login.html', {})
    
    return render(request, 'login.html', {})


@login_required
def dashboard_view(request):
    """
    Simple role-aware dashboard:
    - Shows basic profile information from CustomUser.
    - Later we will extend this to show reports, class sections, etc.
    """
    user = request.user

    # For now, we do not have separate reports / infrastructure apps,
    # so just send counts that can be derived from the current database.
    context = {
        "user": user,
        "role": user.get_role_display(),
        "class_section": getattr(user.class_section, "class_no", None),
        "is_email_verified": user.is_email_verified,
        "assigned_block": user.assigned_block or None,
        # Placeholders (will be wired to real models later)
        "total_reports": 0,
        "open_reports": 0,
        "resolved_reports": 0,
    }
    return render(request, "dashboard.html", context)


@login_required
def logout_view(request):
    """
    Log the user out and send them back to login.
    """
    auth_logout(request)
    messages.success(request, "You have been logged out.")
    return redirect("accounts:login")