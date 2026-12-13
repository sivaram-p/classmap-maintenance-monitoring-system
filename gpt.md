# Comprehensive Project Documentation

This document contains exhaustive technical, conceptual, and codebase details extracted from the project, intended as a complete knowledge base for both AI agents and human developers.

## 1. High-Level Technical and Conceptual Overview

### 1.1 Project Purpose
The project is a Django-based system for Classmap, primarily dealing with classroom mapping, report generation, user accounts (like students, CRs, and admins), and infrastructure management including maintenance reports. It ensures proper resolution of classroom-related issues by assigning priorities, tracking statuses, and handling different user permission levels.

### 1.2 Technology Stack
- **Backend**: Django (Python web framework)
- **Frontend**: HTML5, Vanilla CSS, JavaScript (Django Templates)
- **Database**: SQLite (default Django) or PostgreSQL (depending on settings.py)
- **Architecture**: MVC (Model-View-Template in Django terminology)
- **Key Django Apps**:
  - `accounts`: Handles users, custom models, login, and registration.
  - `dashboard`: Handles various dashboards for different user roles.
  - `infrastructure`: Maps out physical class items and maintenance resources.
  - `reports`: The core module for reporting issues, setting priorities, editing, and resolving items.

## 2. Main Project README

# Classroom Maintenance & Asset Quality Monitoring System
### B.Tech Mini Project — Code Appendix
> All important code sections organized by section for project report / presentation slides.

---

## SECTION 1 — Project Configuration (`settings.py`)
**Purpose:** Shows Django project structure — 5 installed apps, custom auth model, MySQL database, and media file handling for uploaded report photos.

```python
INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'accounts',
    'infrastructure',
    'dashboard',
    'reports',
]

AUTH_USER_MODEL = 'accounts.CustomUser'

DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.mysql',
        'NAME': os.getenv('DB_NAME'),
        'USER': os.getenv('DB_USER'),
        'PASSWORD': os.getenv('DB_PASSWORD'),
        'HOST': 'localhost',
        'PORT': '3306',
    }
}

MEDIA_URL = '/media/'
MEDIA_ROOT = os.path.join(BASE_DIR, 'media')

LOGIN_URL = 'accounts:login'
LOGIN_REDIRECT_URL = 'accounts:dashboard'
LOGOUT_REDIRECT_URL = 'accounts:login'
```

---

## SECTION 2 — URL Routing (`login_backend/urls.py` + `reports/urls.py`)
**Purpose:** Shows the clean URL design — all 5 apps registered with namespaces, media served in debug mode, and the complete reports URL map including the new PDF route.

```python
# login_backend/urls.py
from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
from django.shortcuts import redirect

def home_redirect(request):
    return redirect('accounts:signup')

urlpatterns = [
    path('admin/',      admin.site.urls),
    path('accounts/',   include('accounts.urls')),
    path('dashboard/',  include('dashboard.urls')),
    path('map/',        include('infrastructure.urls')),
    path('reports/',    include('reports.urls')),
    path('',            home_redirect, name='home'),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
```

```python
# reports/urls.py
from django.urls import path
from . import views

app_name = 'reports'

urlpatterns = [
    # Student flow
    path('select-classroom/',                           views.select_classroom,   name='select_classroom'),
    path('classroom/<int:classroom_id>/map/',           views.classroom_map_view, name='classroom_map'),
    path('submit/<int:classroom_id>/',                  views.submit_report,      name='submit_report'),
    path('submit/<int:classroom_id>/<int:asset_id>/',   views.submit_report,      name='submit_report_asset'),
    path('my-reports/',                                 views.my_reports,         name='my_reports'),

    # CR flow
    path('cr/moderate/',                                views.cr_moderate,        name='cr_moderate'),
    path('cr/decide/<int:report_id>/',                  views.cr_submit_decision, name='cr_submit_decision'),

    # Admin flow
    path('admin/all/',                                  views.admin_reports,      name='admin_reports'),
    path('admin/pdf/',                                  views.admin_report_pdf,   name='admin_report_pdf'),
    path('admin/update-status/<int:report_id>/',        views.admin_update_status,name='admin_update_status'),
    path('admin/transfer-classroom/<int:classroom_id>/',views.transfer_classroom, name='transfer_classroom'),
]
```

---

## SECTION 3 — Custom User Model (`accounts/models.py`)
**Purpose:** The core user system. Username is the registration number (primary key). Email domain is enforced to `@cea.ac.in`. Roles are defined as TextChoices. ClassSection supports dual CRs (CR1 + CR2). AdminSecretCode is one-time-use for admin registration.

```python
from django.contrib.auth.models import AbstractUser, BaseUserManager
from django.db import models
from django.core.exceptions import ValidationError
from django.utils.translation import gettext_lazy as _
from django.utils import timezone


class UserRole(models.TextChoices):
    STUDENT     = "student",     "Student"
    CR          = "cr",          "Class Representative"
    MAINTENANCE = "maintenance", "Maintenance Admin"
    SUPERADMIN  = "superadmin",  "Super Admin"


class CustomUserManager(BaseUserManager):
    """Auto-generates username from email prefix on user creation."""
    def _create_user(self, email, password, **extra_fields):
        if not email:
            raise ValueError("The Email field must be set")
        email = self.normalize_email(email)
        username = email.split('@')[0].strip().lower()
        user = self.model(email=email, username=username, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_user(self, email, password=None, **extra_fields):
        extra_fields.setdefault('is_staff', False)
        extra_fields.setdefault('is_superuser', False)
        return self._create_user(email, password, **extra_fields)

    def create_superuser(self, email, password=None, **extra_fields):
        extra_fields.setdefault('is_staff', True)
        extra_fields.setdefault('is_superuser', True)
        return self._create_user(email, password, **extra_fields)


class CustomUser(AbstractUser):
    username = models.CharField(
        max_length=150, primary_key=True,
        verbose_name='Registration Number',
        help_text='Auto-derived from email prefix (e.g. 21cs123)',
    )
    email = models.EmailField(
        _('email address'), unique=True,
        error_messages={'unique': _('A user with that email already exists.')},
    )
    role = models.CharField(
        max_length=20, choices=UserRole.choices, default=UserRole.STUDENT,
    )
    is_email_verified = models.BooleanField(default=False)
    class_section = models.ForeignKey(
        'ClassSection', on_delete=models.SET_NULL,
        null=True, blank=True, related_name='students',
    )
    assigned_block = models.CharField(
        max_length=100, blank=True,
        help_text='For Maintenance Admins: e.g. "Block A". Used for report routing.',
    )
    full_name   = models.CharField(max_length=150, blank=True)
    department  = models.CharField(max_length=100, blank=True)
    profile_picture = models.ImageField(
        upload_to='profile_pictures/%Y/%m/%d/', null=True, blank=True,
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    USERNAME_FIELD  = 'email'
    REQUIRED_FIELDS = []
    objects = CustomUserManager()

    class Meta:
        verbose_name = 'User'
        ordering = ['username']
        indexes = [
            models.Index(fields=['role']),
            models.Index(fields=['email']),
        ]

    def clean(self):
        super().clean()
        if self.email and not self.email.lower().endswith('@cea.ac.in'):
            raise ValidationError(_("Only @cea.ac.in email addresses are allowed."))

    def save(self, *args, **kwargs):
        if not self.username and self.email:
            self.username = self.email.split('@')[0].strip().lower()
        self.full_clean()
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.username} ({self.email}) ({self.get_role_display()})"

    @property
    def managed_section(self):
        """Returns the ClassSection this CR manages (CR1 or CR2 slot)."""
        try:
            return self.managed_class
        except Exception:
            pass
        try:
            return self.managed_class_secondary
        except Exception:
            return None


class ClassSection(models.Model):
    class_no = models.CharField(max_length=50, unique=True)
    cr = models.OneToOneField(
        CustomUser, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='managed_class', limit_choices_to={'role': UserRole.CR},
        verbose_name='CR 1 (Primary)',
    )
    cr2 = models.OneToOneField(
        CustomUser, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='managed_class_secondary', limit_choices_to={'role': UserRole.CR},
        verbose_name='CR 2 (Secondary)',
    )
    assigned_classroom = models.OneToOneField(
        'infrastructure.Classroom', on_delete=models.SET_NULL,
        null=True, blank=True, related_name='assigned_section',
    )
    is_active  = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['class_no']

    def __str__(self):
        return self.class_no

    @property
    def is_empty_placeholder(self):
        return self.class_no.lower() == 'empty'


class AdminSecretCode(models.Model):
    """One-time-use secret code for registering a Maintenance Admin account."""
    code     = models.CharField(max_length=100, unique=True)
    is_used  = models.BooleanField(default=False)
    used_by  = models.ForeignKey(
        CustomUser, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='used_secret_codes',
    )
    used_at    = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def mark_used(self, user):
        if not self.is_used:
            self.is_used = True
            self.used_by = user
            self.used_at = timezone.now()
            self.save()
```

---

## SECTION 4 — Spatial Infrastructure Models (`infrastructure/models.py`)
**Purpose:** Hierarchical spatial model: Building → Floor → Classroom → Asset. Asset stores exact (x, y, width, height, rotation) coordinates for the 2D map. Asset identifiers are auto-generated (e.g. `FAN-S203-001`). `is_exam_hall` doubles the report priority score.

```python
from django.db import models
from django.core.exceptions import ValidationError
from accounts.models import CustomUser


class Building(models.Model):
    name       = models.CharField(max_length=100, unique=True)
    short_code = models.CharField(max_length=10, blank=True, unique=True)
    description = models.TextField(blank=True)
    created_at  = models.DateTimeField(auto_now_add=True)
    updated_at  = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['name']

    def __str__(self):
        return self.name

    def clean(self):
        if not self.short_code and self.name:
            self.short_code = self.name[:2].upper()
        super().clean()


class Floor(models.Model):
    building = models.ForeignKey(Building, on_delete=models.PROTECT, related_name='floors')
    number   = models.CharField(max_length=50, help_text="e.g. Ground, 1st, 2nd")

    class Meta:
        unique_together = ['building', 'number']
        ordering = ['building__name', 'number']

    def __str__(self):
        return f"{self.number} – {self.building.name}"


class Classroom(models.Model):
    floor          = models.ForeignKey(Floor, on_delete=models.PROTECT, related_name='classrooms')
    name           = models.CharField(max_length=50, help_text="e.g. S-203, Lab-1")
    capacity       = models.PositiveIntegerField(null=True, blank=True)
    is_exam_hall   = models.BooleanField(default=False, help_text="Checked = higher priority for reports")
    assigned_admin = models.ForeignKey(
        CustomUser, on_delete=models.SET_NULL, null=True, blank=True,
        limit_choices_to={'role': 'maintenance'}, related_name='assigned_classrooms',
        help_text='Who is responsible for maintenance & reports here',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ['floor', 'name']

    def __str__(self):
        return f"{self.name} ({self.floor})"


class Asset(models.Model):
    ASSET_TYPES = (
        ('fan',      'Ceiling Fan'),
        ('light',    'Tube Light / LED'),
        ('projector','Projector'),
        ('board',    'Whiteboard / Blackboard'),
        ('ac',       'Air Conditioner'),
        ('chair',    'Chair / Desk'),
        ('clock',    'Wall Clock'),
        ('door',     'Door'),
        ('window',   'Window'),
        ('switch',   'Electrical Switch Board'),
        ('other',    'Other / Miscellaneous'),
    )

    classroom   = models.ForeignKey(Classroom, on_delete=models.PROTECT, related_name='assets')
    asset_type  = models.CharField(max_length=20, choices=ASSET_TYPES)
    identifier  = models.CharField(
        max_length=50, unique=True, editable=False,
        help_text="Auto: TYPE-CLASSROOM-NUMBER (e.g. FAN-S203-001)",
    )
    # 2D map position fields
    position_x = models.FloatField(verbose_name="X Position (map)")
    position_y = models.FloatField(verbose_name="Y Position (map)")
    width      = models.FloatField(default=60.0)
    height     = models.FloatField(default=60.0)
    rotation   = models.FloatField(default=0.0, verbose_name="Rotation (degrees)")
    is_active  = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.get_asset_type_display()} {self.identifier}"

    def save(self, *args, **kwargs):
        # Auto-generate unique identifier on first save
        if not self.identifier:
            prefix = self.asset_type.upper()[:3]
            last = Asset.objects.filter(
                classroom=self.classroom, asset_type=self.asset_type
            ).order_by('id').last()
            next_num = 1 if not last else int(last.identifier.split('-')[-1]) + 1
            self.identifier = f"{prefix}-{self.classroom.name}-{next_num:03d}"
        super().save(*args, **kwargs)
```

---

## SECTION 5 — Report Model & Priority Score Algorithm (`reports/models.py`)
**Purpose:** The core business model. The `calculate_priority_score()` function is the most technically original part of the entire project — it computes urgency from criticality, report age, exam hall status, and photo evidence.

```python
from django.db import models
from django.utils import timezone
from django.core.exceptions import ValidationError
from accounts.models import CustomUser
from infrastructure.models import Classroom, Asset


class ReportStatus(models.TextChoices):
    PENDING_CR  = "pending_cr",  "Pending CR Review"
    ACCEPTED    = "accepted",    "Accepted by CR"
    DECLINED    = "declined",    "Declined by CR"
    IN_PROGRESS = "in_progress", "In Progress"
    RESOLVED    = "resolved",    "Resolved"
    REJECTED    = "rejected",    "Rejected"


class ReportCriticality(models.TextChoices):
    LOW    = "low",    "Low"
    MEDIUM = "medium", "Medium"
    HIGH   = "high",   "High"


class IssueType(models.TextChoices):
    MAPPED = "mapped", "Mapped Asset"
    OTHER  = "other",  "Other / General"


def calculate_priority_score(criticality, created_at, is_exam_hall, has_photo):
    """
    Priority Score Formula:
        base          = Low:1 / Medium:3 / High:5
        age_bonus     = min(days_old, 10)
        photo_bonus   = 1 if photo attached else 0
        exam_mult     = 2 if exam hall else 1
        score = (base + age_bonus + photo_bonus) * exam_mult
    Higher score = more urgent on admin priority board.
    """
    base_map = {
        ReportCriticality.LOW:    1,
        ReportCriticality.MEDIUM: 3,
        ReportCriticality.HIGH:   5,
    }
    base      = base_map.get(criticality, 1)
    days_old  = (timezone.now() - created_at).days if created_at else 0
    age_bonus = min(days_old, 10)
    exam_mult = 2 if is_exam_hall else 1
    photo_bonus = 1 if has_photo else 0
    return (base + age_bonus + photo_bonus) * exam_mult


class Report(models.Model):
    reported_by = models.ForeignKey(
        CustomUser, on_delete=models.PROTECT, related_name='reports',
        limit_choices_to={'role': 'student'},
    )
    classroom = models.ForeignKey(Classroom, on_delete=models.PROTECT, related_name='reports')
    asset     = models.ForeignKey(
        Asset, on_delete=models.SET_NULL, null=True, blank=True, related_name='reports',
        help_text='Leave blank for "Other" type reports.',
    )
    issue_type   = models.CharField(max_length=10, choices=IssueType.choices, default=IssueType.OTHER)
    description  = models.TextField()
    photo        = models.ImageField(upload_to='report_photos/%Y/%m/', null=True, blank=True)
    criticality  = models.CharField(max_length=10, choices=ReportCriticality.choices, default=ReportCriticality.LOW)
    status       = models.CharField(max_length=15, choices=ReportStatus.choices, default=ReportStatus.PENDING_CR)
    cr_comment   = models.TextField(blank=True)
    priority_score = models.IntegerField(default=0, editable=False)
    created_at   = models.DateTimeField(auto_now_add=True)
    updated_at   = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-priority_score', '-created_at']
        indexes  = [
            models.Index(fields=['status']),
            models.Index(fields=['classroom']),
            models.Index(fields=['-priority_score']),
        ]

    def save(self, *args, **kwargs):
        """Recalculate priority score on every save."""
        timestamp = self.created_at if self.created_at else timezone.now()
        self.priority_score = calculate_priority_score(
            criticality  = self.criticality,
            created_at   = timestamp,
            is_exam_hall = self.classroom.is_exam_hall,
            has_photo    = bool(self.photo),
        )
        super().save(*args, **kwargs)

    def clean(self):
        super().clean()
        if self.issue_type == IssueType.MAPPED and not self.asset:
            raise ValidationError("Mapped reports must have an asset selected.")
        if self.asset and self.asset.classroom != self.classroom:
            raise ValidationError("Selected asset does not belong to the selected classroom.")

    @property
    def status_css_class(self):
        return {
            'pending_cr': 'b-pending', 'accepted': 'b-accepted',
            'declined': 'b-declined', 'in_progress': 'b-inprog',
            'resolved': 'b-resolved', 'rejected': 'b-rejected',
        }.get(self.status, 'b-low')

    @property
    def criticality_css_class(self):
        return {
            'high': 'b-high', 'medium': 'b-medium', 'low': 'b-low',
        }.get(self.criticality, 'b-low')
```

---

## SECTION 6 — Report Forms (`reports/forms.py`)
**Purpose:** Three form classes that directly implement the 3-level gatekeeper workflow. Student submits → CR moderates with mandatory comment → Admin updates status.

```python
from django import forms
from .models import Report, ReportCriticality, IssueType, ReportStatus


class ReportSubmitForm(forms.ModelForm):
    """Student report submission form. classroom/asset/issue_type are set in view."""
    description = forms.CharField(
        widget=forms.Textarea(attrs={'rows': 4, 'placeholder': 'Describe the issue clearly...'}),
    )
    criticality = forms.ChoiceField(
        choices=ReportCriticality.choices, initial=ReportCriticality.LOW,
    )
    photo = forms.ImageField(required=False, label='Evidence Photo (optional)')

    class Meta:
        model  = Report
        fields = ['description', 'criticality', 'photo']

    def __init__(self, *args, classroom=None, asset=None, issue_type=None, **kwargs):
        super().__init__(*args, **kwargs)
        self._classroom  = classroom
        self._asset      = asset
        self._issue_type = issue_type or (IssueType.MAPPED if asset else IssueType.OTHER)

    def save(self, user, commit=True):
        report = super().save(commit=False)
        report.reported_by = user
        report.classroom   = self._classroom
        report.asset       = self._asset
        report.issue_type  = self._issue_type
        if commit:
            report.save()
        return report


class CRModerateForm(forms.Form):
    """CR Accept/Decline form — comment is MANDATORY per spec (min 10 chars)."""
    ACTION_CHOICES = [
        ('accepted', 'Accept — forward to admin'),
        ('declined', 'Decline — reject this report'),
    ]
    action = forms.ChoiceField(choices=ACTION_CHOICES, widget=forms.RadioSelect())
    cr_comment = forms.CharField(
        widget=forms.Textarea(attrs={'rows': 3, 'placeholder': 'Mandatory: explain your decision...'}),
        label='Comment (mandatory)', min_length=10,
        error_messages={
            'min_length': 'Comment must be at least 10 characters.',
            'required':   'A comment is mandatory when moderating a report.',
        },
    )


class AdminStatusForm(forms.Form):
    """Maintenance Admin form to update report lifecycle status."""
    STATUS_CHOICES = [
        (ReportStatus.IN_PROGRESS, 'Mark as In Progress'),
        (ReportStatus.RESOLVED,    'Mark as Resolved'),
        (ReportStatus.REJECTED,    'Reject this Report'),
    ]
    new_status = forms.ChoiceField(choices=STATUS_CHOICES)
```

---

## SECTION 7 — Registration & Login Views (`accounts/views.py`)
**Purpose:** Shows dual-mode login (registration number OR email), one-time secret code for admin registration, and real-time HTMX email domain validation.

```python
from django.shortcuts import render, redirect
from django.http import HttpResponse
from django.contrib import messages
from django.views import View
from django.contrib.auth import authenticate, login as auth_login, logout as auth_logout
from .forms import RegistrationForm
from .models import CustomUser, AdminSecretCode, UserRole


def check_email(request):
    """HTMX real-time check: validates @cea.ac.in domain and uniqueness."""
    email = request.GET.get('email', '').strip().lower()
    if not email:
        return HttpResponse("")
    if not email.endswith('@cea.ac.in'):
        return HttpResponse('<span class="error">Only @cea.ac.in college emails are allowed.</span>')
    if CustomUser.objects.filter(email__iexact=email).exists():
        return HttpResponse('<span class="error">A user with this email already exists.</span>')
    return HttpResponse("")  # All good


class SignupView(View):
    """Registration view — handles optional admin secret code to assign Maintenance role."""
    template_name = 'signup.html'

    def get(self, request):
        return render(request, self.template_name, {'form': RegistrationForm()})

    def post(self, request):
        form = RegistrationForm(request.POST, request.FILES)
        if form.is_valid():
            user = form.save(commit=False)
            user.save()

            secret_code_input = form.cleaned_data.get('secret_code')
            if secret_code_input:
                try:
                    secret = AdminSecretCode.objects.get(code=secret_code_input, is_used=False)
                    user.role = UserRole.MAINTENANCE
                    user.save(update_fields=["role"])
                    secret.mark_used(user)
                    messages.success(request, "Admin account registered successfully!")
                except AdminSecretCode.DoesNotExist:
                    messages.error(request, "Invalid or already used secret code.")

            auth_login(request, user)
            messages.success(request, "Registration successful!")
            return redirect('home')
        return render(request, self.template_name, {'form': form})


def login_view(request):
    """Supports login with registration number (regno) OR full email address."""
    if request.method == 'POST':
        input_val = request.POST.get('username', '').strip().lower()
        password  = request.POST.get('password')

        # Map registration number to email for Django's auth backend
        if '@' in input_val:
            email_for_auth = input_val
        else:
            try:
                u = CustomUser.objects.get(username__iexact=input_val)
                email_for_auth = u.email
            except CustomUser.DoesNotExist:
                email_for_auth = None

        user = authenticate(request, username=email_for_auth, password=password) if email_for_auth else None

        if user:
            auth_login(request, user)
            return redirect('dashboard:home')
        else:
            messages.error(request, "Invalid username/email or password.")
    return render(request, 'login.html', {})
```

---

## SECTION 8 — Report Submission View (`reports/views.py` — `submit_report`)
**Purpose:** Shows duplicate active-report prevention (per Asset ID), asset/classroom linking, and automatic issue_type branching (Mapped vs Other).

```python
@login_required
def submit_report(request, classroom_id, asset_id=None):
    """
    GET  → show the report form.
    POST → validate, duplicate-check, save.
    asset_id present → MAPPED report.  asset_id absent → OTHER report.
    """
    classroom  = get_object_or_404(Classroom, id=classroom_id)
    asset      = None
    issue_type = IssueType.OTHER

    if asset_id:
        asset      = get_object_or_404(Asset, id=asset_id, classroom=classroom)
        issue_type = IssueType.MAPPED

        # ── Duplicate active report check (spec rule: block if active report exists)
        existing = Report.objects.filter(
            asset=asset,
            status__in=[ReportStatus.PENDING_CR, ReportStatus.ACCEPTED, ReportStatus.IN_PROGRESS],
        ).first()

        if existing:
            messages.warning(
                request,
                f"An active report already exists for {asset.identifier} "
                f"(Status: {existing.get_status_display()}). "
                "No duplicate reports allowed until current one is resolved."
            )
            return redirect('reports:classroom_map', classroom_id=classroom_id)

    if request.method == 'POST':
        form = ReportSubmitForm(
            request.POST, request.FILES,
            classroom=classroom, asset=asset, issue_type=issue_type,
        )
        if form.is_valid():
            report = form.save(user=request.user, commit=True)
            messages.success(request, f"Report submitted! Your ID is #{report.id}.")
            return redirect('reports:my_reports')
    else:
        form = ReportSubmitForm(classroom=classroom, asset=asset, issue_type=issue_type)

    return render(request, 'reports/submit_report.html', {
        'form': form, 'classroom': classroom, 'asset': asset, 'issue_type': issue_type,
    })
```

---

## SECTION 9 — CR Moderation View (`reports/views.py` — `cr_moderate` + `cr_submit_decision`)
**Purpose:** CR sees only "Other" reports from their class section. Accept requires a mandatory comment. All reports — including CR-declined ones — still reach the Maintenance Admin.

```python
@login_required
def cr_moderate(request):
    """CR sees pending 'Other' reports from students in their assigned class."""
    if request.user.role != 'cr':
        messages.warning(request, "Access restricted to Class Representatives.")
        return redirect('dashboard:home')

    managed_class      = request.user.managed_section
    assigned_classroom = managed_class.assigned_classroom if managed_class else None
    students_in_class  = managed_class.students.values_list('pk', flat=True)

    reports_qs = Report.objects.filter(reported_by__in=students_in_class)
    if assigned_classroom:
        reports_qs = reports_qs.filter(classroom=assigned_classroom)

    other_pending = reports_qs.filter(
        status=ReportStatus.PENDING_CR,
    ).select_related('reported_by', 'classroom', 'asset').order_by('-created_at')

    other_decided = reports_qs.filter(
        status__in=[ReportStatus.ACCEPTED, ReportStatus.DECLINED],
    ).select_related('reported_by', 'classroom', 'asset').order_by('-created_at')[:30]

    return render(request, 'reports/cr_moderate.html', {
        'other_pending':    other_pending,
        'other_decided':    other_decided,
        'managed_class':    managed_class,
        'assigned_classroom': assigned_classroom,
    })


@login_required
@require_POST
def cr_submit_decision(request, report_id):
    """Saves CR Accept/Decline decision. Report ALWAYS reaches admin regardless."""
    if request.user.role != 'cr':
        return redirect('dashboard:home')

    report       = get_object_or_404(Report, id=report_id, status=ReportStatus.PENDING_CR)
    managed_class = request.user.managed_section

    if not managed_class or report.reported_by not in managed_class.students.all():
        messages.error(request, "This report does not belong to your class section.")
        return redirect('reports:cr_moderate')

    form = CRModerateForm(request.POST)
    if form.is_valid():
        report.cr_comment = form.cleaned_data['cr_comment']
        report.status     = form.cleaned_data['action']   # 'accepted' or 'declined'
        report.save()
        messages.success(request, f"Report #{report.id} decision saved.")
    return redirect('reports:cr_moderate')
```

---

## SECTION 10 — Admin Priority Dashboard View (`reports/views.py` — `admin_reports`)
**Purpose:** The most data-rich view. Computes priority tier counts, status distribution for charts, and asset health statistics. Supports multi-filter search. Superadmin sees all; regular admin sees only their classrooms.

```python
@login_required
def admin_reports(request):
    if not (request.user.role == 'maintenance' or request.user.is_superuser):
        messages.warning(request, "Access restricted to Maintenance Admins.")
        return redirect('dashboard:home')

    from infrastructure.models import Asset
    from django.db.models import Q

    if request.user.is_superuser:
        base_qs           = Report.objects.all()
        all_classrooms_qs = Classroom.objects.select_related('floor', 'floor__building')
    else:
        base_qs           = Report.objects.filter(classroom__assigned_admin=request.user)
        all_classrooms_qs = Classroom.objects.filter(assigned_admin=request.user).select_related(
            'floor', 'floor__building')

    # Apply filters from GET parameters
    f_status, f_criticality = request.GET.get('status','').strip(), request.GET.get('criticality','').strip()
    f_classroom, f_building = request.GET.get('classroom','').strip(), request.GET.get('building','').strip()
    f_search = request.GET.get('q', '').strip()

    reports = base_qs
    if f_status:      reports = reports.filter(status=f_status)
    if f_criticality: reports = reports.filter(criticality=f_criticality)
    if f_classroom:   reports = reports.filter(classroom_id=f_classroom)
    if f_building:    reports = reports.filter(classroom__floor__building_id=f_building)
    if f_search:
        reports = reports.filter(
            Q(description__icontains=f_search)         |
            Q(reported_by__username__icontains=f_search)|
            Q(classroom__name__icontains=f_search)
        )

    reports = reports.select_related(
        'reported_by','classroom','classroom__floor','classroom__floor__building','asset'
    ).order_by('-priority_score', '-created_at')

    # Priority tier counts (for doughnut chart)
    active = ['pending_cr', 'accepted', 'in_progress']
    tier_critical = base_qs.filter(priority_score__gte=80,       status__in=active).count()
    tier_high     = base_qs.filter(priority_score__range=(50,79), status__in=active).count()
    tier_medium   = base_qs.filter(priority_score__range=(20,49), status__in=active).count()
    tier_low      = base_qs.filter(priority_score__lt=20,         status__in=active).count()

    # Status distribution counts (for status chart)
    status_counts = {
        'pending':     base_qs.filter(status='pending_cr').count(),
        'accepted':    base_qs.filter(status='accepted').count(),
        'in_progress': base_qs.filter(status='in_progress').count(),
        'resolved':    base_qs.filter(status='resolved').count(),
        'declined':    base_qs.filter(status='declined').count(),
        'rejected':    base_qs.filter(status='rejected').count(),
    }

    # Asset health calculation
    classroom_ids    = list(all_classrooms_qs.values_list('id', flat=True))
    total_assets     = Asset.objects.filter(classroom__in=classroom_ids, is_active=True).count()
    faulty_asset_ids = Report.objects.filter(
        classroom__in=classroom_ids, status__in=active, asset__isnull=False,
    ).values_list('asset_id', flat=True).distinct()
    faulty_assets    = len(faulty_asset_ids)
    healthy_assets   = max(total_assets - faulty_assets, 0)

    return render(request, 'reports/admin_reports.html', {
        'reports': reports,
        'tier_critical': tier_critical, 'tier_high': tier_high,
        'tier_medium': tier_medium,     'tier_low': tier_low,
        'status_counts': status_counts,
        'total_assets': total_assets, 'healthy_assets': healthy_assets, 'faulty_assets': faulty_assets,
    })
```

---

## SECTION 11 — CR Promote & Demote Views (`cr_management_views.py`)
**Purpose:** Admin promotes a student to CR (CR1 or CR2 slot). Demotion unlinks CR from section and reverts role to student. The minimum-2-CR rule is enforced at the template/UI level by disabling demote when only 2 CRs remain.

```python
@login_required
@require_POST
def promote_to_cr(request, username):
    """Promotes a student to CR and slots them as CR1 or CR2 for a ClassSection."""
    if not _require_admin(request):
        return redirect('dashboard:home')

    user       = get_object_or_404(CustomUser, username=username)
    section_id = request.POST.get('section_id')
    slot       = request.POST.get('cr_slot', 'cr1')  # 'cr1' or 'cr2'

    if user.role != UserRole.STUDENT:
        messages.error(request, "Only students can be promoted to CR.")
        return redirect('dashboard:cr_management')

    section = get_object_or_404(ClassSection, id=section_id)

    # Promote user
    user.role = UserRole.CR
    user.class_section = section
    user.save(update_fields=['role', 'class_section'])

    if slot == 'cr2':
        if section.cr2 and section.cr2 != user:
            old = section.cr2
            old.role = UserRole.STUDENT
            old.save(update_fields=['role'])
        section.cr2 = user
        section.save(update_fields=['cr2'])
    else:
        if section.cr and section.cr != user:
            old = section.cr
            old.role = UserRole.STUDENT
            old.save(update_fields=['role'])
        section.cr = user
        section.save(update_fields=['cr'])

    messages.success(request, f"{user.username} promoted as {slot.upper()} for {section.class_no}.")
    return redirect('dashboard:cr_section_detail', section_id=section.id)


@login_required
@require_POST
def demote_from_cr(request, username):
    """Demotes a CR back to student. Unlinks them from CR1 or CR2 slot."""
    if not _require_admin(request):
        return redirect('dashboard:home')

    user = get_object_or_404(CustomUser, username=username)
    if user.role != UserRole.CR:
        messages.warning(request, f"{user.username} is not a CR.")
        return redirect('dashboard:cr_management')

    # Unlink from CR1 slot
    try:
        sec = user.managed_class
        if sec:
            sec.cr = None
            sec.save(update_fields=['cr'])
    except Exception:
        pass

    # Unlink from CR2 slot
    try:
        sec = user.managed_class_secondary
        if sec:
            sec.cr2 = None
            sec.save(update_fields=['cr2'])
    except Exception:
        pass

    user.role = UserRole.STUDENT
    user.save(update_fields=['role'])
    messages.success(request, f"{user.username} demoted to Student.")
    return redirect('dashboard:cr_management')
```

---

## SECTION 12 — 2D Interactive Classroom Map (JavaScript / Fabric.js)
**Purpose:** The most unique feature of the project. Assets are rendered on a Fabric.js canvas at exact (x, y) coordinates stored in the database. Assets with active reports are shown in red and made non-clickable. Clicking a free asset navigates directly to the report form with the asset ID pre-filled.

```javascript
// Data injected from Django view context
const ASSETS      = {{ assets_json|safe }};   // Array of asset objects with positions
const SUBMIT_BASE = "{{ report_submit_base_url }}";  // e.g. /reports/submit/5/
const BASE_W = 794, BASE_H = 1123;            // A4 canvas base dimensions

const canvas = new fabric.Canvas('classCanvas', {
    preserveObjectStacking: true,
    selection: false,
    allowTouchScrolling: false,
});
canvas.backgroundColor = '#ffffff';

// Lock all objects — read-only map (no drag/resize for students)
fabric.Object.prototype.hasControls  = false;
fabric.Object.prototype.hasBorders   = false;
fabric.Object.prototype.lockMovementX = true;
fabric.Object.prototype.lockMovementY = true;

// Responsive fit-to-screen scaling
let fitScale = 1;
function fitToScreen() {
    const wrap = document.getElementById('wrapper');
    fitScale = Math.max(Math.min(wrap.clientWidth / BASE_W, wrap.clientHeight / BASE_H), 0.30);
    canvas.setDimensions({ width: BASE_W * fitScale, height: BASE_H * fitScale });
    canvas.setZoom(fitScale);
    canvas.renderAll();
}
window.addEventListener('resize', fitToScreen);
setTimeout(fitToScreen, 80);

// Color scheme per asset type
const COLOR_MAP = {
    fan: '#bfdbfe', light: '#fef08a', board: '#bbf7d0', projector: '#fed7aa',
    clock: '#fbcfe8', switch: '#d6d3d1', door: '#c4b5a5', window: '#bae6fd',
    ac: '#99f6e4', other: '#e9d5ff', default: '#e2e8f0'
};

// Render each asset from database onto the canvas
ASSETS.forEach(asset => {
    const isReported  = asset.has_active_report;
    const fillColor   = isReported ? 'rgba(239,68,68,0.15)' : (COLOR_MAP[asset.asset_type] || COLOR_MAP.default);
    const strokeColor = isReported ? '#ef4444' : '#1e293b';

    // Fabric.js Group: rectangle + label text
    const rect  = new fabric.Rect({
        width: asset.width, height: asset.height,
        fill: fillColor, stroke: strokeColor, strokeWidth: isReported ? 2.5 : 1.5,
        originX: 'center', originY: 'center', rx: 4, ry: 4,
    });
    const label = new fabric.Text(asset.label, {
        fontSize: Math.min(14, asset.width / 5), fontWeight: '600',
        originX: 'center', originY: 'center', fill: '#0f172a',
    });
    const group = new fabric.Group([rect, label], {
        left: asset.position_x, top: asset.position_y,
        angle: asset.rotation || 0,
        selectable: !isReported,
        hoverCursor: isReported ? 'not-allowed' : 'pointer',
    });

    // Tooltip on hover
    group.on('mouseover', function(e) {
        const msg = isReported
            ? `<strong>${asset.label}</strong><br><span style="color:#f87171">⚠️ Active report exists</span>`
            : `<strong>${asset.label}</strong><br><span style="color:#4ade80">✔ Click to report</span>`;
        showTip(e.pointer.x * fitScale, e.pointer.y * fitScale, msg);
    });
    group.on('mouseout', hideTip);

    // Click → navigate to report submission with this asset's ID
    if (!isReported) {
        group.on('mousedown', function() {
            window.location.href = SUBMIT_BASE + asset.id + '/';
        });
    }

    canvas.add(group);
});
canvas.renderAll();

// "Report Other Issue" button → submit form without a specific asset
function openOtherReport() {
    window.location.href = SUBMIT_BASE;  // no asset_id → issue_type = OTHER
}
```

---

## SECTION 13 — Priority Dashboard Charts & Slide-out Drawer (JavaScript)
**Purpose:** Chart.js renders two doughnut charts — Priority Tiers and Status Distribution — both with correct color-coded borders. The "Full Details" button opens a smooth CSS slide-out side drawer (instant, no page reload) instead of a laggy popup modal.

```javascript
// ── Chart.js shared config ──
const chartDefaults = {
    responsive: true, maintainAspectRatio: false,
    plugins: { legend: { position: 'bottom', labels: { color: '#94a3b8', font: { size: 11 } } } }
};

// ── Priority Tier Doughnut Chart ──
new Chart(document.getElementById('priorityChart'), {
    type: 'doughnut',
    data: {
        labels: ['Critical (≥80)', 'High (50-79)', 'Medium (20-49)', 'Low (<20)'],
        datasets: [{
            data: [{{ tier_critical }}, {{ tier_high }}, {{ tier_medium }}, {{ tier_low }}],
            backgroundColor: ['rgba(239,68,68,.70)','rgba(251,191,36,.70)',
                              'rgba(99,102,241,.70)','rgba(148,163,184,.45)'],
            borderColor:     ['rgba(239,68,68,1)',  'rgba(251,191,36,1)',
                              'rgba(99,102,241,1)', 'rgba(148,163,184,.8)'],
            borderWidth: 2
        }]
    },
    options: chartDefaults
});

// ── Status Distribution Doughnut Chart ──
new Chart(document.getElementById('statusChart'), {
    type: 'doughnut',
    data: {
        labels: ['Pending CR','Accepted','In Progress','Resolved','Declined','Rejected'],
        datasets: [{
            data: [{{ status_counts.pending }}, {{ status_counts.accepted }},
                   {{ status_counts.in_progress }}, {{ status_counts.resolved }},
                   {{ status_counts.declined }},   {{ status_counts.rejected }}],
            backgroundColor: ['rgba(251,191,36,.65)','rgba(74,222,128,.65)','rgba(59,130,246,.65)',
                              'rgba(99,102,241,.65)','rgba(248,113,113,.65)','rgba(148,163,184,.45)'],
            borderColor:     ['rgba(251,191,36,1)', 'rgba(74,222,128,1)', 'rgba(59,130,246,1)',
                              'rgba(99,102,241,1)', 'rgba(248,113,113,1)','rgba(148,163,184,.8)'],
            borderWidth: 2
        }]
    },
    options: chartDefaults
});

// ── Asset Health Bars ──
(function() {
    const total   = parseInt("{{ total_assets|default:'0' }}", 10);
    const healthy = parseInt("{{ healthy_assets|default:'0' }}", 10);
    const faulty  = parseInt("{{ faulty_assets|default:'0' }}", 10);
    function pct(n) { return total > 0 ? Math.round(n / total * 100) : 0; }
    document.getElementById('healthyBar').style.width = pct(healthy) + '%';
    document.getElementById('faultyBar').style.width  = pct(faulty)  + '%';
})();

// ── Slide-out Side Drawer (Full Report Details) ──
function openDrawer(id) {
    const d = document.getElementById('rdata-' + id);
    if (!d) return;

    document.getElementById('drawerTitle').textContent = 'Report #' + id;

    let html = '';
    if (d.dataset.photo)
        html += '<img src="' + d.dataset.photo + '" class="drawer-photo" alt="Evidence photo">';

    html += '<div class="drawer-section-label">Priority</div>';
    html += '<div class="drawer-score-chip ' + d.dataset.scoreCls + '">' + d.dataset.score + ' pts</div>';
    html += '<div class="drawer-section-label" style="margin-top:18px">Report Info</div>';
    html += field('Classroom', d.dataset.classroom);
    if (d.dataset.asset) html += field('Asset', d.dataset.asset);
    html += field('Reporter', d.dataset.reporter);
    html += field('Submitted', d.dataset.submitted);
    html += '<div class="drawer-field"><div class="drawer-field-label">Status</div>' +
            '<span class="badge ' + d.dataset.statusCls + '">' + d.dataset.status + '</span></div>';

    html += '<div class="drawer-section-label">Description</div>';
    html += '<div class="drawer-desc-box">' + escHtml(d.dataset.desc) + '</div>';

    if (d.dataset.crComment) {
        html += '<div class="drawer-section-label">CR Decision</div>';
        html += '<div class="drawer-cr-box">' + escHtml(d.dataset.crComment) + '</div>';
    }

    document.getElementById('drawerBody').innerHTML = html;
    document.getElementById('drawerBody').scrollTop = 0;
    document.getElementById('drawerOverlay').classList.add('open');
    document.getElementById('detailDrawer').classList.add('open');
    document.body.style.overflow = 'hidden';
}

function closeDrawer() {
    document.getElementById('drawerOverlay').classList.remove('open');
    document.getElementById('detailDrawer').classList.remove('open');
    document.body.style.overflow = '';
}

document.addEventListener('keydown', e => { if (e.key === 'Escape') closeDrawer(); });
```

---

## SECTION 14 — Django Admin Customization (`reports/admin.py`)
**Purpose:** Custom Django Admin panel for Reports — colored status and criticality badges, sorted columns, fieldsets. Proves the admin panel is fully customized, not used out-of-the-box.

```python
from django.contrib import admin
from django.utils.html import format_html
from .models import Report


@admin.register(Report)
class ReportAdmin(admin.ModelAdmin):
    list_display = (
        'id', 'get_reporter', 'classroom', 'asset',
        'issue_type', 'get_criticality_badge', 'get_status_badge',
        'priority_score', 'created_at',
    )
    list_filter      = ('status', 'criticality', 'issue_type', 'classroom__floor__building')
    search_fields    = ('reported_by__username', 'classroom__name', 'description')
    readonly_fields  = ('priority_score', 'created_at', 'updated_at')
    ordering         = ('-priority_score', '-created_at')
    list_per_page    = 30

    STATUS_COLORS = {
        'pending_cr':  ('#fbbf24', '#1c1400'),
        'accepted':    ('#4ade80', '#052e16'),
        'declined':    ('#f87171', '#1f0000'),
        'in_progress': ('#60a5fa', '#0c1a2e'),
        'resolved':    ('#a3e635', '#1a2e05'),
        'closed':      ('#94a3b8', '#0f172a'),
    }
    CRIT_COLORS = {
        'low':    ('#bbf7d0', '#052e16'),
        'medium': ('#fef08a', '#1c1100'),
        'high':   ('#fca5a5', '#1c0000'),
    }

    @admin.display(description='Reporter', ordering='reported_by__username')
    def get_reporter(self, obj):
        u = obj.reported_by
        return format_html(
            '<strong>{}</strong><br><small style="color:#64748b">{}</small>',
            u.username, u.full_name or '—'
        )

    @admin.display(description='Criticality', ordering='criticality')
    def get_criticality_badge(self, obj):
        bg, fg = self.CRIT_COLORS.get(obj.criticality, ('#e2e8f0', '#0f172a'))
        return format_html(
            '<span style="background:{};color:{};border-radius:8px;padding:2px 10px;font-size:12px;font-weight:700">{}</span>',
            bg, fg, obj.get_criticality_display()
        )

    @admin.display(description='Status', ordering='status')
    def get_status_badge(self, obj):
        bg, fg = self.STATUS_COLORS.get(obj.status, ('#e2e8f0', '#0f172a'))
        return format_html(
            '<span style="background:{};color:{};border-radius:8px;padding:2px 10px;font-size:12px;font-weight:700">{}</span>',
            bg, fg, obj.get_status_display()
        )
```

---

## SECTION 15 — Infrastructure Admin Customization (`infrastructure/admin.py`)
**Purpose:** Django Admin for Buildings, Floors, Classrooms, and Assets. Assets display inline inside Classroom pages. Asset types are shown as color-coded pills. Proves the spatial management panel is fully functional from the admin interface.

```python
from django.contrib import admin
from django.utils.html import format_html
from .models import Building, Floor, Classroom, Asset


class AssetInline(admin.TabularInline):
    """Show assets compactly inside a Classroom admin page."""
    model           = Asset
    extra           = 0
    fields          = ('asset_type','identifier','position_x','position_y','width','height','rotation','is_active')
    readonly_fields = ('identifier',)
    show_change_link = True


@admin.register(Building)
class BuildingAdmin(admin.ModelAdmin):
    list_display  = ('name', 'short_code', 'floor_count', 'created_at')
    search_fields = ('name', 'short_code')

    @admin.display(description='Floors')
    def floor_count(self, obj):
        return obj.floors.count()


@admin.register(Classroom)
class ClassroomAdmin(admin.ModelAdmin):
    list_display = ('name','floor','assigned_admin','is_exam_hall','capacity','asset_count','id')
    list_filter  = ('floor__building', 'is_exam_hall', 'assigned_admin')
    inlines      = [AssetInline]

    @admin.display(description='Assets')
    def asset_count(self, obj):
        count = obj.assets.count()
        return format_html(
            '<span style="color:{};font-weight:600">{}</span>',
            '#4ade80' if count > 0 else '#64748b', count
        )


@admin.register(Asset)
class AssetAdmin(admin.ModelAdmin):
    list_display     = ('identifier', 'colored_type', 'classroom', 'building_name', 'is_active')
    list_filter      = ('asset_type', 'is_active')
    readonly_fields  = ('identifier', 'created_at')

    TYPE_COLORS = {
        'fan':'#bfdbfe','light':'#fef08a','board':'#bbf7d0','projector':'#fed7aa',
        'clock':'#fbcfe8','switch':'#d6d3d1','door':'#c4b5a5','window':'#bae6fd',
        'ac':'#99f6e4','chair':'#e9d5ff','other':'#f1f5f9',
    }

    @admin.display(description='Type')
    def colored_type(self, obj):
        color = self.TYPE_COLORS.get(obj.asset_type, '#e2e8f0')
        return format_html(
            '<span style="background:{};border-radius:8px;padding:2px 10px;font-size:12px;font-weight:600">{}</span>',
            color, obj.get_asset_type_display()
        )

    @admin.display(description='Building')
    def building_name(self, obj):
        return obj.classroom.floor.building.name
```

---

*End of Code Appendix — Classroom Maintenance & Asset Quality Monitoring System*
*Total Sections: 15 | Covers: Models, Views, Forms, URLs, Templates (JS), Admin*

---

---

# DATABASE SCHEMA — Sample Data Tables
### Classroom Maintenance & Asset Quality Monitoring System
> 10 necessary tables (8 core project tables + 2 Django junction tables).
> All values below are realistic sample data matching the actual database structure.

---

## TABLE 1 — `accounts_customuser`
**Description:** Stores every user. `username` = registration number = Primary Key. `role` decides the dashboard. Email must end with `@cea.ac.in`. `assigned_block` is only for Maintenance Admins.

| username (PK) | email                    | role        | full_name       | department       | is_email_verified | assigned_block | class_section_id |
| :------------ | :----------------------- | :---------- | :-------------- | :--------------- | :---------------: | :------------- | :--------------: |
| 21cs101       | 21cs101@cea.ac.in        | student     | Arjun Menon     | Computer Science | True              | NULL           | 1                |
| 21cs102       | 21cs102@cea.ac.in        | student     | Devika Nair     | Computer Science | True              | NULL           | 1                |
| 21ec201       | 21ec201@cea.ac.in        | student     | Rahul Krishnan  | Electronics      | True              | NULL           | 2                |
| 21ec202       | 21ec202@cea.ac.in        | student     | Anjali Pillai   | Electronics      | True              | NULL           | 2                |
| 21cs150       | 21cs150@cea.ac.in        | cr          | Sivaram P       | Computer Science | True              | NULL           | 1                |
| 21ec250       | 21ec250@cea.ac.in        | cr          | Meera Raj       | Electronics      | True              | NULL           | 2                |
| maint01       | maint01@cea.ac.in        | maintenance | Suresh Kumar    | Maintenance Dept | True              | Block A        | NULL             |
| maint02       | maint02@cea.ac.in        | maintenance | Priya Varma     | Maintenance Dept | True              | Block B        | NULL             |

---

## TABLE 2 — `accounts_classsection`
**Description:** Represents a class group like "S3 CSA". Has CR1 and optional CR2 slots. `assigned_classroom_id` links the section to a room. "Empty" row is the built-in buffer used during CR transfers between sections.

| id (PK) | class_no | cr_id   | cr2_id | assigned_classroom_id | is_active |
| :-----: | :------- | :------ | :----- | :-------------------: | :-------: |
| 1       | S3 CSA   | 21cs150 | NULL   | 3                     | True      |
| 2       | S3 ECB   | 21ec250 | NULL   | 5                     | True      |
| 3       | S5 CSA   | NULL    | NULL   | NULL                  | True      |
| 4       | Empty    | NULL    | NULL   | NULL                  | True      |

---

## TABLE 3 — `accounts_adminsecretcode`
**Description:** One-time-use codes for Maintenance Admin registration. Once used, `is_used` becomes True and `used_by_id` is set. The code can never be reused — enforced inside the `SignupView`.

| id (PK) | code           | is_used | used_by_id | used_at             | created_at          |
| :-----: | :------------- | :-----: | :--------- | :------------------ | :------------------ |
| 1       | MAINT@CEA2024  | True    | maint01    | 2024-08-12 09:30:00 | 2024-08-01 10:00:00 |
| 2       | ADMIN#BLOCK2   | True    | maint02    | 2024-08-15 11:45:00 | 2024-08-01 10:00:00 |
| 3       | CEA$MAINT2025  | False   | NULL       | NULL                | 2025-01-01 08:00:00 |
| 4       | SECURE!KEY99   | False   | NULL       | NULL                | 2025-06-01 08:00:00 |

---

## TABLE 4 — `infrastructure_building`
**Description:** Top of the spatial hierarchy. Each campus building is one row. `short_code` is auto-derived (first 2 letters uppercased) and used as a prefix in auto-generated asset identifiers.

| id (PK) | name                   | short_code | description                                     | created_at          |
| :-----: | :--------------------- | :--------: | :---------------------------------------------- | :------------------ |
| 1       | Main Block             | MB         | Primary academic block with S-series classrooms | 2024-07-10 09:00:00 |
| 2       | Computer Science Block | CS         | Dedicated CS department block with labs         | 2024-07-10 09:05:00 |
| 3       | Electronics Block      | EC         | Electronics and Communication dept block        | 2024-07-10 09:10:00 |
| 4       | Library Block          | LB         | Central library and reading halls               | 2024-07-11 10:00:00 |

---

## TABLE 5 — `infrastructure_floor`
**Description:** Floors inside buildings. `number` is a string label (not integer) to support "Ground", "1st", "Basement-1". Combination of `building_id + number` must be unique.

| id (PK) | building_id | number | description                       | created_at          |
| :-----: | :---------: | :----- | :-------------------------------- | :------------------ |
| 1       | 1           | Ground | Ground floor of Main Block        | 2024-07-10 09:15:00 |
| 2       | 1           | 1st    | First floor of Main Block         | 2024-07-10 09:16:00 |
| 3       | 1           | 2nd    | Second floor of Main Block        | 2024-07-10 09:17:00 |
| 4       | 2           | Ground | Ground floor of CS Block          | 2024-07-10 09:20:00 |
| 5       | 2           | 1st    | First floor of CS Block           | 2024-07-10 09:21:00 |
| 6       | 3           | Ground | Ground floor of Electronics Block | 2024-07-10 09:25:00 |

---

## TABLE 6 — `infrastructure_classroom`
**Description:** Individual rooms on each floor. `is_exam_hall = True` applies a 2× multiplier to all report priority scores from that room. `assigned_admin_id` decides which Maintenance Admin receives the reports.

| id (PK) | floor_id | name     | capacity | is_exam_hall | assigned_admin_id | created_at          |
| :-----: | :------: | :------- | :------: | :----------: | :---------------- | :------------------ |
| 1       | 1        | S-101    | 60       | False        | maint01           | 2024-07-12 10:00:00 |
| 2       | 2        | S-201    | 60       | False        | maint01           | 2024-07-12 10:05:00 |
| 3       | 3        | S-301    | 60       | False        | maint01           | 2024-07-12 10:10:00 |
| 4       | 3        | S-302    | 120      | **True**     | maint01           | 2024-07-12 10:15:00 |
| 5       | 4        | CS-Lab-1 | 40       | False        | maint02           | 2024-07-12 10:20:00 |
| 6       | 5        | CS-Lab-2 | 40       | False        | maint02           | 2024-07-12 10:25:00 |
| 7       | 6        | EC-Lab-1 | 40       | False        | maint02           | 2024-07-12 10:30:00 |

---

## TABLE 7 — `infrastructure_asset`
**Description:** Each clickable asset on the 2D classroom map. `identifier` is auto-generated as `TYPE-CLASSROOMNAME-NUMBER`. Fields `position_x`, `position_y`, `width`, `height`, `rotation` store exact Fabric.js canvas coordinates. `is_active = False` means the asset is decommissioned and not shown on the map.

| id (PK) | classroom_id | asset_type | identifier       | position_x | position_y | width | height | rotation | is_active |
| :-----: | :----------: | :--------- | :--------------- | :--------: | :--------: | :---: | :----: | :------: | :-------: |
| 1       | 3            | fan        | FAN-S301-001     | 120.0      | 80.0       | 70.0  | 70.0   | 0.0      | True      |
| 2       | 3            | fan        | FAN-S301-002     | 350.0      | 80.0       | 70.0  | 70.0   | 0.0      | True      |
| 3       | 3            | fan        | FAN-S301-003     | 580.0      | 80.0       | 70.0  | 70.0   | 0.0      | True      |
| 4       | 3            | light      | LIG-S301-001     | 120.0      | 200.0      | 90.0  | 30.0   | 0.0      | True      |
| 5       | 3            | projector  | PRO-S301-001     | 380.0      | 50.0       | 100.0 | 60.0   | 0.0      | True      |
| 6       | 3            | board      | BOA-S301-001     | 200.0      | 900.0      | 300.0 | 80.0   | 0.0      | True      |
| 7       | 3            | switch     | SWI-S301-001     | 30.0       | 400.0      | 40.0  | 50.0   | 0.0      | True      |
| 8       | 4            | ac         | AC-S302-001      | 100.0      | 60.0       | 120.0 | 60.0   | 0.0      | True      |
| 9       | 5            | projector  | PRO-CS-Lab-1-001 | 370.0      | 55.0       | 100.0 | 60.0   | 0.0      | True      |
| 10      | 3            | fan        | FAN-S301-004     | 120.0      | 500.0      | 70.0  | 70.0   | 0.0      | **False** |

---

## TABLE 8 — `reports_report`
**Description:** Central table of the system. `priority_score` is auto-calculated on every save. Reports with `asset_id = NULL` are "Other" type. Status flows: `pending_cr` → `accepted/declined` → `in_progress` → `resolved/rejected`. `cr_comment` is mandatory for CR decisions.

| id  | reported_by_id | classroom_id | asset_id | issue_type | criticality | status      | priority_score | description (short)              | cr_comment                       | created_at          |
| :-: | :------------- | :----------: | :------: | :--------- | :---------: | :---------- | :------------: | :------------------------------- | :------------------------------- | :------------------ |
| 1   | 21cs101        | 3            | 1        | mapped     | high        | in_progress | 14             | Fan making loud grinding noise   | Verified — fan is broken         | 2026-02-20 10:15:00 |
| 2   | 21cs102        | 3            | 5        | mapped     | medium      | accepted    | 8              | Projector display flickering     | Issue confirmed, needs attention | 2026-02-22 09:00:00 |
| 3   | 21ec201        | 4            | 8        | mapped     | high        | pending_cr  | **32**         | AC not cooling, strange sound    | NULL                             | 2026-03-01 11:30:00 |
| 4   | 21cs101        | 3            | NULL     | other      | low         | declined    | 2              | Chairs in back row are broken    | Not a mapped asset issue         | 2026-02-25 14:00:00 |
| 5   | 21ec202        | 7            | NULL     | other      | medium      | resolved    | 4              | Electrical socket sparking       | Fixed by electrician             | 2026-02-18 08:45:00 |
| 6   | 21cs102        | 3            | 4        | mapped     | low         | pending_cr  | 3              | Tube light on left side broken   | NULL                             | 2026-03-04 16:20:00 |
| 7   | 21cs101        | 4            | 8        | mapped     | high        | pending_cr  | **32**         | AC leaking water onto the floor  | NULL                             | 2026-03-05 09:10:00 |

> **Priority Score Note — Reports #3 and #7:** Classroom S-302 has `is_exam_hall = True`.
> Formula: `(base:5 + age_bonus:8 + photo_bonus:1) × exam_multiplier:2 = 28` (score varies by report age).
> Exam hall reports always appear first on the admin priority dashboard.

---

## TABLE 9 — `accounts_customuser_groups`
**Description:** Auto-created Django junction table linking CustomUser to Django's built-in permission groups (`auth_group`). In this project, all access is controlled via the `role` field on CustomUser and view-level role checks. Django groups are not used — this table is intentionally empty.

| id (PK) | customuser_id | group_id |
| :-----: | :------------ | :------: |
| —       | *(No records — role field used instead of Django permission groups)* | — |

---

## TABLE 10 — `accounts_customuser_user_permissions`
**Description:** Auto-created Django junction table for individual model-level permissions. Like the groups table, this is not used in this project. All route protection uses the `role` field + `@login_required` decorator + explicit role checks in every view function.

| id (PK) | customuser_id | permission_id |
| :-----: | :------------ | :-----------: |
| —       | *(No records — all access control via role field + view-level role checks)* | — |

---

## Database Relationship Map

```
accounts_customuser  (username = PK = Registration Number)
    |
    |--[FK]---------> accounts_classsection        (class_section_id)
    |                      |
    |                      |--[OneToOne]---------> accounts_customuser     (cr_id  = CR1 slot)
    |                      |--[OneToOne]---------> accounts_customuser     (cr2_id = CR2 slot)
    |                      +--[OneToOne]---------> infrastructure_classroom (assigned_classroom_id)
    |
    +--[FK]---------> infrastructure_classroom    (assigned_admin_id -> Maintenance Admin)

infrastructure_building
    +--[FK]---------> infrastructure_floor        (building_id)
                           +--[FK]--------------> infrastructure_classroom  (floor_id)
                                                       +--[FK]------------> infrastructure_asset (classroom_id)

reports_report
    |--[FK]---------> accounts_customuser         (reported_by_id)
    |--[FK]---------> infrastructure_classroom    (classroom_id)
    +--[FK, NULL]--> infrastructure_asset         (asset_id -- NULL for Other type reports)

accounts_adminsecretcode
    +--[FK, NULL]--> accounts_customuser          (used_by_id -- NULL until code is used)
```

---

*End of Database Schema Section*
*Total Tables Shown : 10 (8 core project tables + 2 Django junction tables)*
*Tables Skipped (pure Django internals, not part of project design):*
`auth_group` | `auth_permission` | `auth_group_permissions` | `django_admin_log` | `django_content_type` | `django_migrations` | `django_session`

---

# SYSTEM ALGORITHMS
### Core Logic Workflows (Simplified)

---

### Algorithm 1: Student User Registration
1. Receive user details including registration number, email, and password.
2. Check if the registration number already exists in the system.
3. Verify that the email address ends with the institution's domain.
4. Set the default user role to 'student'.
5. Hash the password for security.
6. Create and save the new user account in the database.
7. Redirect the new user to the login page.

### Algorithm 2: Maintenance Admin Registration
1. Ask the administrative user for their details and a secret authorization code.
2. Check if the provided secret code exists in the database.
3. Verify if the secret code has already been used by someone else.
4. Create the new admin account with the 'maintenance' role.
5. Mark the secret authorization code as used.
6. Link the used code to the newly created admin account.
7. Redirect the new admin to the login page.

### Algorithm 3: User Login Process
1. Take the user's email address and password from the login form.
2. Look up the email address in the database to find the account.
3. Compare the entered password with the saved hashed password.
4. If they do not match, show an "Invalid credentials" error message.
5. If they match, create an active session for the user.
6. Check the user's assigned role (student, CR, or maintenance).
7. Redirect the user to their specific dashboard based on their role.

### Algorithm 4: Dashboard Access and Routing
1. Check if the person trying to access the dashboard is logged in.
2. If not logged in, immediately redirect them to the login page.
3. Read the logged-in user's role from their profile.
4. If the role is 'student', load the Student Dashboard interface.
5. If the role is 'cr', load the Class Representative Dashboard interface.
6. If the role is 'maintenance', load the Maintenance Dashboard interface.
7. Display the correct customized dashboard to the user.

### Algorithm 5: Selecting a Building and Floor
1. Open the "Select Classroom" map page.
2. Load a list of all buildings that have at least one classroom.
3. Show these available buildings in a dropdown menu.
4. Wait for the user to select a building.
5. Find all floors that belong to the selected building.
6. Show these floors in the second dropdown menu.
7. Wait for the user to select a specific floor.

### Algorithm 6: Selecting an Individual Classroom
1. Wait for the user to pick a building and floor.
2. Search the database for all classrooms located on that specific floor.
3. Create a clickable button for each classroom found.
4. Highlight the button in yellow if it is marked as an exam hall.
5. Display all the classroom buttons in a grid layout on the page.
6. Listen for the user to click on one of the classroom buttons.
7. Open the interactive map for the clicked classroom.

### Algorithm 7: Rendering the Classroom Interactive Map
1. Find the specific classroom that the user selected.
2. Get the list of all active physical assets inside that classroom.
3. Load the interactive canvas area on the screen.
4. Draw each asset as a shape at its saved X and Y coordinates.
5. Add a text label showing the asset's type on top of the shape.
6. Color the shape based on its equipment type (like fan, light, AC).
7. Display the completed layout map to the user.

### Algorithm 8: Checking for Faulty Assets on the Map
1. Look at each asset inside the rendered classroom map.
2. Search the database for any open reports linked to that specific asset.
3. Check if the report status is "pending", "accepted", or "in progress".
4. If an open report exists, color the asset red on the map.
5. Disable clicking on that red asset to prevent duplicate reports.
6. Show a warning message when the user hovers over the red asset.
7. Allow normal clicking only for assets without open reports.

### Algorithm 9: Submitting a Map-Based Report
1. Wait for the user to click a healthy, green asset on the map.
2. Open the report submission form.
3. Automatically fill in the classroom name and the asset ID.
4. Mark the report type straight to a "Mapped" issue.
5. Ask the user to provide a text description and an optional photo.
6. Calculate a priority score based on the classroom and issue details.
7. Save the new report into the database and show a success message.

### Algorithm 10: Submitting an "Other" Issue Report
1. Wait for the user to tap the "Report Other Issue" button below the map.
2. Open the report submission form without any pre-filled asset.
3. Mark the report type as an "Other" non-mapped issue.
4. Ask the user to describe the problem manually in a text box.
5. Set the priority score to a slightly lower base value.
6. Save the report to the database.
7. Route the report to the Class Representative for moderation.

### Algorithm 11: Calculating the Report Priority Score
1. Start with a base score depending on the specific type of issue.
2. Add extra points if the report contains a supporting photo.
3. Calculate how many days old the report currently is.
4. Add extra points for every day the report remains unresolved.
5. Check if the classroom is marked as an important exam hall.
6. If it is an exam hall, multiply the total score by two.
7. Save the final score and use it to sort the admin's task list.

### Algorithm 12: Class Representative Moderation List
1. Open the Class Representative (CR) Dashboard.
2. Identify which class section the CR is in charge of.
3. Find all "Other" non-mapped reports submitted by students in that class.
4. Filter out any reports that have already been fully handled.
5. Sort the remaining pending reports from newest to oldest.
6. Display the list of pending reports on the screen.
7. Allow the CR to click on a report to view its full details.

### Algorithm 13: CR Accepting or Declining a Report
1. Show the full details of a student's "Other" report to the CR.
2. Ask the CR to click either the "Accept" or "Decline" button.
3. Require the CR to type a mandatory comment explaining their decision.
4. Stop the submission if the comment box is left empty.
5. Update the report's status to accepted or declined based on the choice.
6. Attach the CR's written comment to the report record.
7. Save the changes to the database and return to the list.

### Algorithm 14: Loading the Maintenance Dashboard
1. Verify the current user has the maintenance admin privileges.
2. Find all pending reports from classrooms assigned to this specific admin.
3. Sort the reports so the highest priority score appears at the very top.
4. Calculate how many reports belong to critical, high, medium, and low tiers.
5. Generate visual charts and graphs using these calculated numbers.
6. Count how many total assets are healthy versus faulty.
7. Display the statistics panels and the sorted report list to the admin.

### Algorithm 15: Filtering Reports in the Admin List
1. Read the user's selected filters from the top dropdown menus.
2. If a status filter is selected, hide reports that do not match it.
3. If a priority filter is selected, keep only matching reports.
4. If a building or classroom filter is chosen, hide reports from other areas.
5. If text is typed into the search bar, match it against report descriptions.
6. Apply all rules simultaneously to narrow down the report list.
7. Display the final filtered list of reports to the admin.

### Algorithm 16: Processing Admin Status Updates
1. Wait for the admin to select a new status for an active report.
2. Check if the requested status transition makes logical sense.
3. If changing to "Resolved", check if a closing update message is provided.
4. Apply the new status firmly to the report record.
5. Update the "last modified" timestamp on the report.
6. Save the record persistently in the main database.
7. Refresh the dashboard so the report moves to the correct section.

### Algorithm 17: Linking a Student to a Class Section
1. Open the "Manage Students" page on the CR dashboard.
2. Allow the CR to search for an existing student by their registration number.
3. Verify that the student is not already assigned to another class section.
4. Attach the selected student profile directly to the CR's class section.
5. Save the updated student profile correctly to the database.
6. Show a success message confirming the addition.
7. Refresh the class roster to display the newly added student.

### Algorithm 18: Removing a Student from a Class Section
1. Display the list of all students currently enrolled in the CR's section.
2. Wait for the CR to click exactly on the "Remove" button next to a student.
3. Ask the CR to confirm they definitely want to remove this person.
4. Detach the class section link entirely from the student's profile.
5. Save the modified student profile back to the database.
6. Display a message explicitly confirming the removal.
7. Refresh the list to show the student is securely no longer there.

### Algorithm 19: Promoting a Student to Class Representative
1. Open the administration section specifically designed for managing CRs.
2. Find a specific student using their unique registration number.
3. Check if the destination class section has an empty, available CR slot.
4. Change the student's security role permanently from 'student' to 'cr'.
5. Assign them to the empty CR1 or CR2 position within the class section.
6. Save these changes to both the user and class section databases.
7. Display a success message indicating that the student is now a CR.

### Algorithm 20: Demoting a Class Representative
1. Locate the current CR in the top-level administration management panel.
2. Check if demoting them would leave the class with too critically few CRs.
3. If legally allowed, change their security role back to 'student'.
4. Remove their name entirely from the CR1 or CR2 slot of their class section.
5. Unlink any specific classroom management administrative privileges connected to them.
6. Save the updated user profile completely ensuring data integrity.
7. Notify the admin with a message that the demotion was successful.


---

## 3. Complete Directory Structure

```text
S-10/
    readme.md
    login_backend/
        fix.py
        manage.py
        login_backend/
            asgi.py
            __init__.py
            settings.py
            urls.py
            wsgi.py
        dashboard/
            models.py
            __init__.py
            apps.py
            admin.py
            cr_management_views.py
            tests.py
            urls.py
            views.py
            templates/
                cr_dashboard.html
                base_dashboard.html
                cr_management.html
                maintenance_dashboard.html
                cr_section_detail.html
                cr_students.html
                map_editor.html
                student_dashboard.html
        accounts/
            models.py
            __init__.py
            apps.py
            forms.py
            admin.py
            tests.py
            urls.py
            views.py
            static/
                style.css
            templates/
                login.html
                dashboard.html
                signup.html
        infrastructure/
            models.py
            __init__.py
            apps.py
            admin.py
            tests.py
            urls.py
            views.py
        reports/
            models.py
            __init__.py
            apps.py
            forms.py
            admin.py
            urls.py
            views.py
            templates/
                reports/
                    classroom_map.html
                    select_classroom.html
                    edit_report.html
                    submit_report.html
                    admin_reports.html
                    my_reports.html
                    admin_report_pdf.html
                    cr_moderate.html
```

---

## 4. Complete Codebase Details

The following section presents every single file that forms the application, maintaining the original structure, code flow, and logic.

### File: `generate_doc.py`

```python
import os

PROJECT_DIR = "/Users/sivaram.p/classmap-mm/S-10"
OUTPUT_FILE = "/Users/sivaram.p/classmap-mm/S-10/gpt.md"

EXCLUDE_DIRS = {".git", "__pycache__", "migrations", "media", ".venv", "env", "node_modules", ".gemini"}
INCLUDE_EXT = {".py", ".html", ".css", ".js", ".md", ".txt"}

def generate_doc():
    with open(OUTPUT_FILE, "w", encoding="utf-8") as out:
        out.write("# Comprehensive Project Documentation\n\n")
        out.write("This document contains exhaustive technical, conceptual, and codebase details extracted from the project, intended as a complete knowledge base for both AI agents and human developers.\n\n")
        
        # 1. Conceptual and Technical Overview
        out.write("## 1. High-Level Technical and Conceptual Overview\n\n")
        out.write("### 1.1 Project Purpose\n")
        out.write("The project is a Django-based system for Classmap, primarily dealing with classroom mapping, report generation, user accounts (like students, CRs, and admins), and infrastructure management including maintenance reports. It ensures proper resolution of classroom-related issues by assigning priorities, tracking statuses, and handling different user permission levels.\n\n")
        
        out.write("### 1.2 Technology Stack\n")
        out.write("- **Backend**: Django (Python web framework)\n")
        out.write("- **Frontend**: HTML5, Vanilla CSS, JavaScript (Django Templates)\n")
        out.write("- **Database**: SQLite (default Django) or PostgreSQL (depending on settings.py)\n")
        out.write("- **Architecture**: MVC (Model-View-Template in Django terminology)\n")
        out.write("- **Key Django Apps**:\n")
        out.write("  - `accounts`: Handles users, custom models, login, and registration.\n")
        out.write("  - `dashboard`: Handles various dashboards for different user roles.\n")
        out.write("  - `infrastructure`: Maps out physical class items and maintenance resources.\n")
        out.write("  - `reports`: The core module for reporting issues, setting priorities, editing, and resolving items.\n\n")

        # 2. Add README if exists
        readme_path = os.path.join(PROJECT_DIR, "readme.md")
        if os.path.exists(readme_path):
            out.write("## 2. Main Project README\n\n")
            with open(readme_path, "r", encoding="utf-8") as f:
                out.write(f.read())
            out.write("\n\n---\n\n")
            
        # 3. Directory Structure
        out.write("## 3. Complete Directory Structure\n\n")
        out.write("```text\n")
        for root, dirs, files in os.walk(PROJECT_DIR):
            dirs[:] = [d for d in dirs if d not in EXCLUDE_DIRS]
            level = root.replace(PROJECT_DIR, '').count(os.sep)
            indent = ' ' * 4 * (level)
            out.write(f"{indent}{os.path.basename(root)}/\n")
            subindent = ' ' * 4 * (level + 1)
            for f in files:
                if any(f.endswith(ext) for ext in INCLUDE_EXT) and f not in ["gpt.md", "generate_doc.py", ".DS_Store"]:
                    out.write(f"{subindent}{f}\n")
        out.write("```\n\n---\n\n")
        
        # 4. Codebase Mapping
        out.write("## 4. Complete Codebase Details\n\n")
        out.write("The following section presents every single file that forms the application, maintaining the original structure, code flow, and logic.\n\n")
        
        for root, dirs, files in os.walk(PROJECT_DIR):
            dirs[:] = [d for d in dirs if d not in EXCLUDE_DIRS]
            for file in files:
                if any(file.endswith(ext) for ext in INCLUDE_EXT) and file not in ["gpt.md", "readme.md"]:
                    file_path = os.path.join(root, file)
                    rel_path = os.path.relpath(file_path, PROJECT_DIR)
                    out.write(f"### File: `{rel_path}`\n\n")
                    
                    ext = os.path.splitext(file)[1][1:]
                    if ext == "py": lang = "python"
                    elif ext == "html": lang = "html"
                    elif ext == "css": lang = "css"
                    elif ext == "js": lang = "javascript"
                    elif ext == "md": lang = "markdown"
                    else: lang = "text"
                    
                    out.write(f"```{lang}\n")
                    try:
                        with open(file_path, "r", encoding="utf-8") as f:
                            out.write(f.read())
                    except Exception as e:
                        out.write(f"Error reading file: {e}\n")
                    out.write(f"\n```\n\n---\n\n")

if __name__ == "__main__":
    print("Generating comprehensive documentation at", OUTPUT_FILE)
    generate_doc()
    print("Generation complete!")

```

---

### File: `login_backend/fix.py`

```python
import pathlib
f = pathlib.Path("reports/templates/reports/admin_reports.html")
t = f.read_text()
t = t.replace('f_status==val', 'f_status == val')
t = t.replace('f_criticality==val', 'f_criticality == val')
t = t.replace('f_classroom==c.id|stringformat:"s"', 'f_classroom == c.id|stringformat:"s"')
t = t.replace('f_building==b.id|stringformat:"s"', 'f_building == b.id|stringformat:"s"')
t = t.replace("report.status=='in_progress'", "report.status == 'in_progress'")
t = t.replace("report.status=='resolved'", "report.status == 'resolved'")
t = t.replace("report.status=='rejected'", "report.status == 'rejected'")
f.write_text(t)

```

---

### File: `login_backend/manage.py`

```python
#!/usr/bin/env python
"""Django's command-line utility for administrative tasks."""
import os
import sys


def main():
    """Run administrative tasks."""
    os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'login_backend.settings')
    try:
        from django.core.management import execute_from_command_line
    except ImportError as exc:
        raise ImportError(
            "Couldn't import Django. Are you sure it's installed and "
            "available on your PYTHONPATH environment variable? Did you "
            "forget to activate a virtual environment?"
        ) from exc
    execute_from_command_line(sys.argv)


if __name__ == '__main__':
    main()

```

---

### File: `login_backend/login_backend/asgi.py`

```python
"""
ASGI config for login_backend project.

It exposes the ASGI callable as a module-level variable named ``application``.

For more information on this file, see
https://docs.djangoproject.com/en/4.2/howto/deployment/asgi/
"""

import os

from django.core.asgi import get_asgi_application

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'login_backend.settings')

application = get_asgi_application()

```

---

### File: `login_backend/login_backend/__init__.py`

```python

```

---

### File: `login_backend/login_backend/settings.py`

```python
"""
Django settings for login_backend project.

Generated by 'django-admin startproject' using Django 4.2.19.

For more information on this file, see
https://docs.djangoproject.com/en/4.2/topics/settings/

For the full list of settings and their values, see
https://docs.djangoproject.com/en/4.2/ref/settings/
"""
import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()
# Build paths inside the project like this: BASE_DIR / 'subdir'.
BASE_DIR = Path(__file__).resolve().parent.parent

# Quick-start development settings - unsuitable for production
# See https://docs.djangoproject.com/en/4.2/howto/deployment/checklist/

# SECURITY WARNING: keep the secret key used in production secret!
SECRET_KEY = os.getenv('SECRET_KEY')

# SECURITY WARNING: don't run with debug turned on in production!
DEBUG = True
#'*'
ALLOWED_HOSTS = ['*'] # '*'


# Application definition

INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'accounts',
    'infrastructure',
    'dashboard',
    'reports',           # ← NEW: fault reporting system
]
AUTH_USER_MODEL = 'accounts.CustomUser'
MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'login_backend.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [BASE_DIR / 'templates'],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.debug',
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
            ],
        },
    },
]

WSGI_APPLICATION = 'login_backend.wsgi.application'


# Database
# https://docs.djangoproject.com/en/4.2/ref/settings/#databases

DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.mysql',
        'NAME': os.getenv('DB_NAME'),
        'USER': os.getenv('DB_USER'),
        'PASSWORD': os.getenv('DB_PASSWORD'),
        'HOST': 'localhost',
        'PORT': '3306',
    }
}


# Password validation
# https://docs.djangoproject.com/en/4.2/ref/settings/#auth-password-validators

AUTH_PASSWORD_VALIDATORS = [
    {
        'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator',
    },
]


# Internationalization
# https://docs.djangoproject.com/en/4.2/topics/i18n/

LANGUAGE_CODE = 'en-us'

TIME_ZONE = 'Asia/Kolkata'

USE_I18N = True

USE_TZ = True


# Static files (CSS, JavaScript, Images)
# https://docs.djangoproject.com/en/4.2/howto/static-files/

STATIC_URL = 'static/'
STATIC_ROOT = os.path.join(BASE_DIR, 'static')

MEDIA_URL = '/media/'
MEDIA_ROOT = os.path.join(BASE_DIR, 'media')

# Default primary key field type
# https://docs.djangoproject.com/en/4.2/ref/settings/#default-auto-field

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

LOGIN_URL = 'accounts:login'
LOGIN_REDIRECT_URL = 'accounts:dashboard'
LOGOUT_REDIRECT_URL = 'accounts:login'
```

---

### File: `login_backend/login_backend/urls.py`

```python
"""
URL configuration for login_backend project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/4.2/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.contrib import admin
from django.urls import path,include
from django.conf import settings
from django.conf.urls.static import static
from django.shortcuts import redirect

def home_redirect(request):
    return redirect('accounts:signup')  # or 'accounts:login'

urlpatterns = [
    path('admin/', admin.site.urls),
    path('accounts/', include('accounts.urls')),
    path('dashboard/', include('dashboard.urls')),
    path('map/', include('infrastructure.urls')),
    path('reports/', include('reports.urls')),    # ← NEW
    path('', home_redirect, name='home'),
]
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)




```

---

### File: `login_backend/login_backend/wsgi.py`

```python
"""
WSGI config for login_backend project.

It exposes the WSGI callable as a module-level variable named ``application``.

For more information on this file, see
https://docs.djangoproject.com/en/4.2/howto/deployment/wsgi/
"""

import os

from django.core.wsgi import get_wsgi_application

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'login_backend.settings')

application = get_wsgi_application()

```

---

### File: `login_backend/dashboard/models.py`

```python
from django.db import models

# Create your models here.

```

---

### File: `login_backend/dashboard/__init__.py`

```python

```

---

### File: `login_backend/dashboard/apps.py`

```python
from django.apps import AppConfig


class DashboardConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'dashboard'

```

---

### File: `login_backend/dashboard/admin.py`

```python
from django.contrib import admin

# Register your models here.

```

---

### File: `login_backend/dashboard/cr_management_views.py`

```python
# dashboard/cr_management_views.py
"""
CR Management views — Maintenance Admins only.
Handles ClassSections with dual-CR support (CR1 + CR2) and assigned classroom.

Ownership rule:
  - Superadmin sees / can edit ALL sections.
  - Maintenance admin sees / can only edit sections they created (created_by=request.user).
"""
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.views.decorators.http import require_POST
from django.contrib import messages
from django.db.models import Q

from accounts.models import CustomUser, ClassSection, UserRole
from infrastructure.models import Classroom


def _require_admin(request):
    return request.user.role == 'maintenance' or request.user.is_superuser


def _owned_sections(request):
    """
    Returns a queryset of ClassSections visible to the current admin.
    Superadmin → all sections.
    Maintenance admin → only sections they created.
    """
    qs = ClassSection.objects.prefetch_related('students').select_related(
        'cr', 'cr2', 'assigned_classroom',
        'assigned_classroom__floor',
        'assigned_classroom__floor__building'
    ).order_by('class_no')

    if request.user.is_superuser:
        return qs
    return qs.filter(created_by=request.user)


def _can_access_section(request, section):
    """Returns True if the current admin is allowed to access this section."""
    if request.user.is_superuser:
        return True
    return section.created_by == request.user


# ───────────────────────────── Main Panel ─────────────────────────────

@login_required
def cr_management(request):
    if not _require_admin(request):
        messages.warning(request, "Access restricted to Maintenance Admins.")
        return redirect('dashboard:home')

    search_query = request.GET.get('q', '').strip()
    search_results = []
    if search_query:
        search_results = CustomUser.objects.filter(
            Q(username__icontains=search_query) |
            Q(full_name__icontains=search_query) |
            Q(email__icontains=search_query)
        ).select_related('class_section').order_by('role', 'username')[:20]

    all_sections = _owned_sections(request)

    # Classrooms: superadmin sees all; regular admin sees only their assigned ones
    if request.user.is_superuser:
        all_classrooms = Classroom.objects.select_related(
            'floor', 'floor__building'
        ).order_by('floor__building__name', 'floor__number', 'name')
    else:
        all_classrooms = Classroom.objects.filter(
            assigned_admin=request.user
        ).select_related(
            'floor', 'floor__building'
        ).order_by('floor__building__name', 'floor__number', 'name')

    unassigned_students = CustomUser.objects.filter(
        role=UserRole.STUDENT,
        class_section__isnull=True,
    ).order_by('username')

    context = {
        'page_title': 'CR & Class Section Management',
        'all_sections': all_sections,
        'all_classrooms': all_classrooms,
        'unassigned_students': unassigned_students,
        'search_query': search_query,
        'search_results': search_results,
    }
    return render(request, 'cr_management.html', context)


# ───────────────────────────── Create Section ─────────────────────────────

@login_required
@require_POST
def create_class_section(request):
    if not _require_admin(request):
        messages.warning(request, "Access restricted.")
        return redirect('dashboard:home')

    class_no = request.POST.get('class_no', '').strip().upper()
    if not class_no:
        messages.error(request, "Class/Section name is required.")
        return redirect('dashboard:cr_management')

    if ClassSection.objects.filter(class_no=class_no).exists():
        messages.error(request, f"Class section '{class_no}' already exists.")
        return redirect('dashboard:cr_management')

    ClassSection.objects.create(class_no=class_no, created_by=request.user)
    messages.success(request, f"Class section '{class_no}' created.")
    return redirect('dashboard:cr_management')


# ───────────────────────────── Promote to CR ─────────────────────────────

@login_required
@require_POST
def promote_to_cr(request, username):
    if not _require_admin(request):
        messages.warning(request, "Access restricted.")
        return redirect('dashboard:home')

    user = get_object_or_404(CustomUser, username=username)
    section_id = request.POST.get('section_id')
    slot = request.POST.get('cr_slot', 'cr1')  # 'cr1' or 'cr2'

    if user.role != UserRole.STUDENT:
        messages.error(request, "Only students can be promoted to CR.")
        if section_id:
            return redirect('dashboard:cr_section_detail', section_id=section_id)
        return redirect('dashboard:cr_management')

    section = get_object_or_404(ClassSection, id=section_id) if section_id else None
    if not section:
        messages.error(request, "You must select a class section.")
        return redirect('dashboard:cr_management')

    if not _can_access_section(request, section):
        messages.error(request, "You do not have permission to modify this section.")
        return redirect('dashboard:cr_management')

    # Promote user to CR first
    user.role = UserRole.CR
    user.class_section = section
    user.save(update_fields=['role', 'class_section'])

    if slot == 'cr2':
        if section.cr2 and section.cr2 != user:
            old = section.cr2
            old.role = UserRole.STUDENT
            old.save(update_fields=['role'])
            messages.info(request, f"Previous CR2 {old.username} demoted to Student.")
        section.cr2 = user
        section.save(update_fields=['cr2'])
        messages.success(request, f"✅ {user.full_name or user.username} promoted as CR2 for {section.class_no}.")
    else:
        if section.cr and section.cr != user:
            old = section.cr
            old.role = UserRole.STUDENT
            old.save(update_fields=['role'])
            messages.info(request, f"Previous CR1 {old.username} demoted to Student.")
        section.cr = user
        section.save(update_fields=['cr'])
        messages.success(request, f"✅ {user.full_name or user.username} promoted as CR1 for {section.class_no}.")

    return redirect('dashboard:cr_section_detail', section_id=section.id)


# ───────────────────────────── Demote CR ─────────────────────────────

@login_required
@require_POST
def demote_from_cr(request, username):
    if not _require_admin(request):
        messages.warning(request, "Access restricted.")
        return redirect('dashboard:home')

    user = get_object_or_404(CustomUser, username=username)

    if user.role != UserRole.CR:
        messages.warning(request, f"{user.username} is not a CR.")
        return redirect('dashboard:cr_management')

    # Capture section ID BEFORE any role/relationship changes
    redirect_section_id = None
    try:
        sec1 = user.managed_class
        if sec1:
            if not _can_access_section(request, sec1):
                messages.error(request, "You do not have permission to modify this section.")
                return redirect('dashboard:cr_management')
            redirect_section_id = sec1.id
            sec1.cr = None
            sec1.save(update_fields=['cr'])
    except Exception:
        pass
    try:
        sec2 = user.managed_class_secondary
        if sec2:
            if not _can_access_section(request, sec2):
                messages.error(request, "You do not have permission to modify this section.")
                return redirect('dashboard:cr_management')
            if redirect_section_id is None:
                redirect_section_id = sec2.id
            sec2.cr2 = None
            sec2.save(update_fields=['cr2'])
    except Exception:
        pass

    user.role = UserRole.STUDENT
    user.save(update_fields=['role'])
    messages.success(request, f"{user.full_name or user.username} demoted to Student.")

    if redirect_section_id:
        return redirect('dashboard:cr_section_detail', section_id=redirect_section_id)
    return redirect('dashboard:cr_management')


# ───────────────────────────── Add Student to Section ─────────────────────────────

@login_required
@require_POST
def add_student_to_section(request, section_id):
    if not _require_admin(request):
        messages.warning(request, "Access restricted.")
        return redirect('dashboard:home')

    section = get_object_or_404(ClassSection, id=section_id)

    if not _can_access_section(request, section):
        messages.error(request, "You do not have permission to modify this section.")
        return redirect('dashboard:cr_management')

    username = request.POST.get('username', '').strip().lower()

    if not username:
        messages.error(request, "Please enter a registration number.")
        return redirect('dashboard:cr_section_detail', section_id=section.id)

    user = CustomUser.objects.filter(username=username).first()
    if not user:
        messages.error(request, f"No user found: '{username}'.")
        return redirect('dashboard:cr_section_detail', section_id=section.id)

    if user.role not in (UserRole.STUDENT, UserRole.CR):
        messages.error(request, "Only students can be added to class sections.")
        return redirect('dashboard:cr_section_detail', section_id=section.id)

    old = user.class_section
    user.class_section = section
    user.save(update_fields=['class_section'])

    if old and old != section:
        messages.info(request, f"Moved {user.username} from {old.class_no} → {section.class_no}.")
    else:
        messages.success(request, f"✅ {user.full_name or user.username} added to {section.class_no}.")
    return redirect('dashboard:cr_section_detail', section_id=section.id)


# ───────────────────────────── Remove Student from Section ─────────────────────────────

@login_required
@require_POST
def remove_student_from_section(request, username):
    if not _require_admin(request):
        messages.warning(request, "Access restricted.")
        return redirect('dashboard:home')

    user = get_object_or_404(CustomUser, username=username)
    if not user.class_section:
        messages.warning(request, f"{user.username} is not in any section.")
        return redirect('dashboard:cr_management')

    old_section = user.class_section
    old_section_id = old_section.id
    old_name = old_section.class_no

    if not _can_access_section(request, old_section):
        messages.error(request, "You do not have permission to modify this section.")
        return redirect('dashboard:cr_management')

    user.class_section = None
    user.save(update_fields=['class_section'])
    messages.success(request, f"{user.full_name or user.username} removed from {old_name}.")
    return redirect('dashboard:cr_section_detail', section_id=old_section_id)


# ───────────────────────────── Assign Classroom to Section ─────────────────────────────

@login_required
def assign_classroom_to_section(request, section_id):
    if not _require_admin(request):
        messages.warning(request, "Access restricted.")
        return redirect('dashboard:home')

    section = get_object_or_404(ClassSection, id=section_id)

    if not _can_access_section(request, section):
        messages.error(request, "You do not have permission to modify this section.")
        return redirect('dashboard:cr_management')

    classroom_id = request.POST.get('classroom_id', '').strip()

    if not classroom_id:
        section.assigned_classroom = None
        section.save(update_fields=['assigned_classroom'])
        messages.success(request, f"Cleared assigned classroom for {section.class_no}.")
        return redirect('dashboard:cr_section_detail', section_id=section_id)

    classroom = get_object_or_404(Classroom, id=classroom_id)

    # Regular admins can only assign classrooms they own
    if not request.user.is_superuser and classroom.assigned_admin != request.user:
        messages.error(request, f"'{classroom.name}' is not assigned to you.")
        return redirect('dashboard:cr_section_detail', section_id=section_id)

    # Enforce uniqueness: reject if already assigned to a DIFFERENT section
    conflict = ClassSection.objects.filter(
        assigned_classroom=classroom
    ).exclude(id=section_id).first()
    if conflict:
        messages.error(
            request,
            f"'{classroom.name}' is already assigned to section {conflict.class_no}. "
            f"Remove it there first before assigning here."
        )
        return redirect('dashboard:cr_section_detail', section_id=section_id)

    section.assigned_classroom = classroom
    section.save(update_fields=['assigned_classroom'])
    messages.success(
        request,
        f"\u2705 {classroom.name} ({classroom.floor.building.name}) assigned to {section.class_no}."
    )
    return redirect('dashboard:cr_section_detail', section_id=section_id)


# ───────────────────────────── Section Detail ─────────────────────────────

@login_required
def cr_section_detail(request, section_id):
    """Shows the full edit panel for a single ClassSection."""
    if not _require_admin(request):
        messages.warning(request, "Access restricted.")
        return redirect('dashboard:home')

    section = get_object_or_404(
        ClassSection.objects.select_related(
            'cr', 'cr2', 'assigned_classroom',
            'assigned_classroom__floor',
            'assigned_classroom__floor__building'
        ),
        id=section_id
    )

    if not _can_access_section(request, section):
        messages.error(request, "You do not have permission to view this section.")
        return redirect('dashboard:cr_management')

    # Available classrooms: superadmin sees all unassigned; regular admin only their own
    already_taken = ClassSection.objects.filter(
        assigned_classroom__isnull=False
    ).exclude(id=section_id).values_list('assigned_classroom_id', flat=True)

    if request.user.is_superuser:
        available_classrooms = Classroom.objects.select_related(
            'floor', 'floor__building'
        ).exclude(id__in=already_taken).order_by(
            'floor__building__name', 'floor__number', 'name'
        )
    else:
        available_classrooms = Classroom.objects.filter(
            assigned_admin=request.user
        ).select_related(
            'floor', 'floor__building'
        ).exclude(id__in=already_taken).order_by(
            'floor__building__name', 'floor__number', 'name'
        )

    context = {
        'page_title': f'Edit Section — {section.class_no}',
        'section': section,
        'available_classrooms': available_classrooms,
    }
    return render(request, 'cr_section_detail.html', context)


# ───────────────────────────── Delete Section ─────────────────────────────

@login_required
@require_POST
def delete_class_section(request, section_id):
    if not _require_admin(request):
        messages.warning(request, "Access restricted.")
        return redirect('dashboard:home')

    section = get_object_or_404(ClassSection, id=section_id)

    if not _can_access_section(request, section):
        messages.error(request, "You do not have permission to delete this section.")
        return redirect('dashboard:cr_management')

    if section.students.exists():
        messages.error(request, f"Cannot delete '{section.class_no}' — has {section.students.count()} student(s).")
        return redirect('dashboard:cr_management')
    if section.cr or section.cr2:
        messages.error(request, f"Cannot delete '{section.class_no}' — CR still assigned.")
        return redirect('dashboard:cr_management')

    name = section.class_no
    section.delete()
    messages.success(request, f"Section '{name}' deleted.")
    return redirect('dashboard:cr_management')

```

---

### File: `login_backend/dashboard/tests.py`

```python
from django.test import TestCase

# Create your tests here.

```

---

### File: `login_backend/dashboard/urls.py`

```python
# dashboard/urls.py
from django.urls import path
from . import views
from . import cr_management_views as cr_views

app_name = 'dashboard'

urlpatterns = [
    # Core dashboards
    path('', views.dashboard_redirect, name='home'),
    path('student/', views.student_dashboard, name='student'),
    path('cr/', views.cr_dashboard, name='cr'),
    path('cr/students/', views.cr_students, name='cr_students'),
    path('cr/students/add/', views.cr_add_student, name='cr_add_student'),
    path('cr/students/remove/<str:username>/', views.cr_remove_student, name='cr_remove_student'),
    path('maintenance/', views.maintenance_dashboard, name='maintenance'),

    # CR & Class Section Management — main picker list
    path('cr-management/', cr_views.cr_management, name='cr_management'),
    path('cr-management/create-section/', cr_views.create_class_section, name='create_class_section'),

    # Section detail (edit one section)
    path('cr-management/<int:section_id>/', cr_views.cr_section_detail, name='cr_section_detail'),
    path('cr-management/<int:section_id>/assign-classroom/', cr_views.assign_classroom_to_section, name='assign_classroom_to_section'),

    # User actions
    path('cr-management/promote/<str:username>/', cr_views.promote_to_cr, name='promote_to_cr'),
    path('cr-management/demote/<str:username>/', cr_views.demote_from_cr, name='demote_from_cr'),
    path('cr-management/add-student/<int:section_id>/', cr_views.add_student_to_section, name='add_student_to_section'),
    path('cr-management/remove-student/<str:username>/', cr_views.remove_student_from_section, name='remove_student_from_section'),
    path('cr-management/delete-section/<int:section_id>/', cr_views.delete_class_section, name='delete_class_section'),
]
```

---

### File: `login_backend/dashboard/views.py`

```python
# dashboard/views.py
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db.models import Q
from django.views.decorators.http import require_POST

from accounts.models import CustomUser
from infrastructure.models import Building, Floor, Classroom
from reports.models import Report, ReportStatus, IssueType


@login_required
def dashboard_redirect(request):
    """
    After login → automatically redirect to the correct role-based dashboard.
    This is the single entry point for all logged-in users.
    """
    user = request.user

    if user.role == 'maintenance' or user.is_superuser:
        return redirect('dashboard:maintenance')

    elif user.role == 'cr':
        # Safety: if DB shows CR but they have no managed section (e.g. stale session
        # after demotion was applied while user was logged in), send to student view
        if user.managed_section is None:
            return redirect('dashboard:student')
        return redirect('dashboard:cr')

    else:
        # Default = student
        return redirect('dashboard:student')


@login_required
def student_dashboard(request):
    user = request.user
    all_reports    = Report.objects.filter(reported_by=user)
    open_reports   = all_reports.filter(status__in=[
        ReportStatus.PENDING_CR,
        ReportStatus.ACCEPTED,
        ReportStatus.IN_PROGRESS,
    ])
    resolved_count = all_reports.filter(status=ReportStatus.RESOLVED).count()

    section = user.class_section
    context = {
        'page_title': 'Student Dashboard',
        'role': user.get_role_display(),
        'full_name': user.full_name,
        'email': user.email,
        'department': user.department,
        'class_section': section,
        'section_cr': section.cr if section else None,
        'section_cr2': section.cr2 if section else None,
        'section_classroom': section.assigned_classroom if section else None,
        'assigned_block': user.assigned_block,
        'is_email_verified': user.is_email_verified,
        'total_reports':    all_reports.count(),
        'open_reports':     open_reports.count(),
        'resolved_reports': resolved_count,
    }
    return render(request, 'student_dashboard.html', context)


@login_required
def cr_dashboard(request):
    if request.user.role != 'cr':
        messages.warning(request, "Access restricted to Class Representatives.")
        return redirect('dashboard:home')

    user = request.user
    managed_class = user.managed_section

    # Guard: role=cr but no managed section (demoted while logged in)
    if not managed_class:
        messages.warning(request, "You are no longer assigned as a CR. Please log in again.")
        return redirect('dashboard:student')

    # Pending count: based on CLASSROOM (matches cr_moderate routing fix)
    assigned_classroom = managed_class.assigned_classroom
    pending_to_moderate = 0
    if assigned_classroom:
        try:
            pending_to_moderate = Report.objects.filter(
                classroom=assigned_classroom,
                status=ReportStatus.PENDING_CR,
            ).count()
        except Exception:
            pending_to_moderate = 0

    context = {
        'page_title': 'CR Dashboard',
        'role': user.get_role_display(),
        'full_name': user.full_name,
        'email': user.email,
        'department': user.department,
        'class_section': managed_class.class_no,
        'students_count': managed_class.students.count(),
        'reports_to_moderate': pending_to_moderate,
        'managed_classroom_id': managed_class.assigned_classroom_id,
    }
    return render(request, 'cr_dashboard.html', context)


@login_required
def cr_students(request):
    """CR views the list of students in their class section, with optional search."""
    if request.user.role != 'cr':
        messages.warning(request, "Access restricted to Class Representatives.")
        return redirect('dashboard:home')

    section = request.user.managed_section
    if not section:
        messages.info(request, "You are not assigned to a class section yet.")
        return redirect('dashboard:home')

    search_q = request.GET.get('q', '').strip()
    students = section.students.order_by('username').select_related('class_section')
    if search_q:
        students = students.filter(
            Q(username__icontains=search_q) |
            Q(full_name__icontains=search_q) |
            Q(email__icontains=search_q)
        )

    context = {
        'page_title': f'Students — {section.class_no}',
        'section': section,
        'students': students,
        'assigned_classroom': section.assigned_classroom,
        'search_q': search_q,
    }
    return render(request, 'cr_students.html', context)


@login_required
@require_POST
def cr_add_student(request):
    """CR adds a student to their section by registration number."""
    if request.user.role != 'cr':
        messages.warning(request, "Access restricted to Class Representatives.")
        return redirect('dashboard:home')

    section = request.user.managed_section
    if not section:
        messages.error(request, "You are not assigned to a class section.")
        return redirect('dashboard:home')

    reg_no = request.POST.get('reg_no', '').strip()
    if not reg_no:
        messages.error(request, "Please enter a registration number.")
        return redirect('dashboard:cr_students')

    try:
        student = CustomUser.objects.get(username=reg_no)
    except CustomUser.DoesNotExist:
        messages.error(request, f"No user found with registration number '{reg_no}'.")
        return redirect('dashboard:cr_students')

    if student.role == 'cr':
        messages.error(request, f"'{reg_no}' is a CR and cannot be added as a student.")
        return redirect('dashboard:cr_students')

    if student.class_section == section:
        messages.info(request, f"'{reg_no}' is already in your section.")
        return redirect('dashboard:cr_students')

    student.class_section = section
    student.save(update_fields=['class_section'])
    messages.success(request, f"Student '{reg_no}' added to {section.class_no}.")
    return redirect('dashboard:cr_students')


@login_required
@require_POST
def cr_remove_student(request, username):
    """CR removes a student from their section."""
    if request.user.role != 'cr':
        messages.warning(request, "Access restricted to Class Representatives.")
        return redirect('dashboard:home')

    section = request.user.managed_section
    if not section:
        messages.error(request, "You are not assigned to a class section.")
        return redirect('dashboard:home')

    student = get_object_or_404(CustomUser, username=username)

    if student.class_section != section:
        messages.error(request, f"'{username}' is not in your section.")
        return redirect('dashboard:cr_students')

    if student.role == 'cr':
        messages.error(request, f"'{username}' is a CR — demote them via admin first.")
        return redirect('dashboard:cr_students')

    student.class_section = None
    student.save(update_fields=['class_section'])
    messages.success(request, f"Student '{username}' removed from {section.class_no}.")
    return redirect('dashboard:cr_students')


@login_required
def maintenance_dashboard(request):
    if not (request.user.role == 'maintenance' or request.user.is_superuser):
        messages.warning(request, "Access restricted to Maintenance Admins.")
        return redirect('dashboard:home')

    user = request.user

    # Classrooms assigned to this admin
    my_classrooms = Classroom.objects.filter(
        assigned_admin=user
    ).select_related('floor', 'floor__building').order_by(
        'floor__building__name', 'floor__number', 'name'
    )
    my_floors = Floor.objects.filter(
        classrooms__in=my_classrooms
    ).select_related('building').distinct().order_by('building__name', 'number')
    my_buildings = Building.objects.filter(
        floors__in=my_floors
    ).distinct().order_by('name')

    # All-infra querysets for create-forms
    buildings = Building.objects.all().order_by('name')
    floors = Floor.objects.select_related('building').order_by('building__name', 'number')

    # Real report counts for the dashboard
    assigned_classroom_ids = my_classrooms.values_list('id', flat=True)
    active_statuses = [ReportStatus.PENDING_CR, ReportStatus.ACCEPTED, ReportStatus.IN_PROGRESS]

    pending_count   = Report.objects.filter(
        classroom__in=assigned_classroom_ids,
        status=ReportStatus.PENDING_CR,
    ).count()
    high_priority   = Report.objects.filter(
        classroom__in=assigned_classroom_ids,
        status__in=active_statuses,
        classroom__is_exam_hall=True,
    ).count()

    from accounts.models import CustomUser as _CU
    all_admins = _CU.objects.filter(role='maintenance').order_by('username')

    context = {
        'page_title': 'Maintenance Dashboard',
        'role': user.get_role_display(),
        'full_name': user.full_name,
        'email': user.email,
        'department': user.department,
        'assigned_classrooms_count': user.assigned_classrooms.count(),
        'my_buildings': my_buildings,
        'my_floors': my_floors,
        'my_classrooms': my_classrooms,
        'buildings': buildings,
        'floors': floors,
        'pending_reports_count': pending_count,
        'high_priority_count':   high_priority,
        'all_admins': all_admins,
    }
    return render(request, 'maintenance_dashboard.html', context)
```

---

### File: `login_backend/dashboard/templates/cr_dashboard.html`

```html
{% extends 'base_dashboard.html' %}

{% block title %}CR Dashboard – {{ user.username }}{% endblock %}

{% block extra_head %}
<style>
    .card {
        max-width: 900px !important;
    }

    .action-section {
        margin-bottom: 24px;
    }

    .action-title {
        font-size: 11px;
        font-weight: 700;
        color: #c9d1d9;
        text-transform: uppercase;
        letter-spacing: 0.08em;
        margin-bottom: 14px;
        padding-bottom: 10px;
        border-bottom: 1px solid rgba(255, 255, 255, 0.07);
    }

    .action-btns {
        display: flex;
        flex-wrap: wrap;
        gap: 10px;
    }

    .action-btn {
        display: inline-flex;
        align-items: center;
        gap: 8px;
        border-radius: 12px;
        padding: 11px 20px;
        font-size: 13px;
        font-weight: 600;
        cursor: pointer;
        text-decoration: none;
        transition: all 0.2s ease;
        border: none;
        font-family: inherit;
        white-space: nowrap;
    }

    .action-btn.primary {
        background: #ffffff;
        color: #0f172a;
    }

    .action-btn.primary:hover {
        background: #f1f5f9;
        box-shadow: 0 0 22px rgba(255, 255, 255, 0.20);
        transform: scale(1.02);
    }

    .action-btn.glass {
        background: rgba(255, 255, 255, 0.07);
        color: #e2e8f0;
        border: 1px solid rgba(255, 255, 255, 0.12);
    }

    .action-btn.glass:hover {
        background: rgba(255, 255, 255, 0.13);
        color: #ffffff;
        box-shadow: 0 4px 16px rgba(0, 0, 0, 0.3);
        transform: translateY(-1px);
    }

    .action-btn.disabled {
        background: rgba(255, 255, 255, 0.04);
        color: #aab4c0;
        border: 1px solid rgba(255, 255, 255, 0.07);
        cursor: not-allowed;
    }

    /* ── Info tiles ── */
    .info-tiles {
        display: flex;
        flex-wrap: wrap;
        gap: 12px;
        margin-bottom: 24px;
    }

    .info-tile {
        flex: 1;
        min-width: 130px;
        background: rgba(255, 255, 255, 0.04);
        border: 1px solid rgba(255, 255, 255, 0.08);
        border-radius: 14px;
        padding: 16px 18px;
        text-align: center;
    }

    .info-tile .num {
        font-size: 26px;
        font-weight: 700;
        line-height: 1;
    }

    .info-tile .lbl {
        font-size: 11px;
        color: #b0bec5;
        text-transform: uppercase;
        letter-spacing: 0.06em;
        margin-top: 4px;
    }

    .num.amber {
        color: #fbbf24;
    }

    .num.blue {
        color: #60a5fa;
    }

    /* ── Pending alert badge ── */
    .pending-alert {
        display: inline-flex;
        align-items: center;
        gap: 8px;
        background: rgba(251, 191, 36, 0.10);
        border: 1px solid rgba(251, 191, 36, 0.25);
        border-radius: 12px;
        padding: 10px 16px;
        font-size: 13px;
        color: #fbbf24;
        font-weight: 600;
        margin-bottom: 16px;
    }

    .tip-text {
        font-size: 12px;
        color: #aab4c0;
        margin-bottom: 14px;
        line-height: 1.6;
    }
</style>
{% endblock %}

{% block extra_content %}

{# ── Class Info tiles ── #}
<div class="info-tiles">
    <div class="info-tile">
        <div class="num blue">{{ students_count }}</div>
        <div class="lbl">Students in Class</div>
    </div>
    <div class="info-tile">
        <div class="num amber">{{ reports_to_moderate }}</div>
        <div class="lbl">Pending Moderation</div>
    </div>
</div>

{# ── Moderation Section ── #}
<div class="action-section">
    <div class="action-title">📋 Report Moderation</div>

    {% if reports_to_moderate > 0 %}
    <div class="pending-alert">
        ⚠️ {{ reports_to_moderate }} report{{ reports_to_moderate|pluralize }} need{{ reports_to_moderate|pluralize:"s," }} your decision!
    </div>
    {% endif %}

    <p class="tip-text">
        Review "Other" reports from your students. You must accept or decline each one with a mandatory comment.
        Mapped asset reports go directly to the admin — you can view them here.
    </p>

    <div class="action-btns">
        <a href="{% url 'reports:cr_moderate' %}" class="action-btn primary">
            ⚖️ Go to Moderation Panel
        </a>
    </div>
</div>

{# ── Student Management Section ── #}
<div class="action-section">
    <div class="action-title">👥 Class: {{ class_section }}</div>
    <p class="tip-text">
        Add or remove students from your class section. Only your Maintenance Admin can assign you as CR.
    </p>
    <div class="action-btns">
        <a href="{% url 'dashboard:cr_students' %}" class="action-btn glass">
            👥 View My Students ({{ students_count }})
        </a>
        {% if class_section %}
        <a href="{% url 'reports:classroom_map' managed_classroom_id %}" class="action-btn glass"
            style="{% if not managed_classroom_id %}pointer-events:none;opacity:.5{% endif %}">
            🗺️ My Classroom Map
        </a>
        {% endif %}
    </div>
</div>

{% endblock %}
```

---

### File: `login_backend/dashboard/templates/base_dashboard.html`

```html
{% load static %}
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{% block title %}Dashboard – {{ user.username }}{% endblock %}</title>
    <link rel="stylesheet" href="{% static 'style.css' %}">
    {% block extra_head %}{% endblock %}
    <style>
    /* ── Compact avatar nav additions ── */
    .nav-avatar-wrap { position:relative; }
    .nav-avatar {
        width:36px; height:36px; border-radius:50%; object-fit:cover;
        border:2px solid rgba(255,255,255,.18); cursor:pointer;
        transition:border-color .2s, transform .2s;
        display:block;
    }
    .nav-avatar:hover { border-color:rgba(255,255,255,.50); transform:scale(1.07); }

    /* Profile slide-down card */
    .profile-card {
        display:none;
        position:absolute; top:calc(100% + 10px); right:0;
        width:300px;
        background:#0f172a;
        border:1px solid rgba(255,255,255,.12);
        border-radius:18px;
        padding:20px;
        z-index:9999;
        box-shadow:0 16px 48px rgba(0,0,0,.6);
        animation: slideIn .2s ease;
    }
    .profile-card.open { display:block; }
    @keyframes slideIn { from{opacity:0;transform:translateY(-8px)} to{opacity:1;transform:translateY(0)} }
    .profile-card-avatar {
        width:64px; height:64px; border-radius:50%; object-fit:cover;
        border:2px solid rgba(255,255,255,.20); margin-bottom:14px; display:block;
    }
    .profile-card-name { font-size:15px; font-weight:700; color:#f1f5f9; margin-bottom:2px; }
    .profile-card-role { font-size:11px; text-transform:uppercase; letter-spacing:.07em; color:#6366f1; font-weight:700; margin-bottom:12px; }
    .profile-card-row { font-size:12px; color:#b0bec5; margin-bottom:6px; display:flex; gap:6px; }
    .profile-card-row span { color:#c9d1d9; }
    .profile-card-divider { border:none; border-top:1px solid rgba(255,255,255,.07); margin:12px 0; }
    /* Dashboard role label */
    .dash-role-label {
        font-size:11px; text-transform:uppercase; letter-spacing:.08em;
        font-weight:700; color:#6366f1; margin-bottom:4px;
    }
    </style>
</head>
<body>
    <nav>
        <ul>
            <li><a class="active" href="{% url 'dashboard:home' %}">DASHBOARD</a></li>
        </ul>
        <ul id="nav-right">
            <li><h3 class="username">{{ user.get_role_display }} • {{ user.username }}</h3></li>
            <li><a class="logout" href="{% url 'accounts:logout' %}">LOGOUT</a></li>
            <li class="nav-avatar-wrap">
                {% if user.profile_picture %}
                <img src="{{ user.profile_picture.url }}" class="nav-avatar" id="navAvatar" alt="Profile" onclick="toggleProfile()">
                {% else %}
                <img src="https://cdn-icons-png.flaticon.com/512/747/747376.png" class="nav-avatar" id="navAvatar" alt="Profile" onclick="toggleProfile()">
                {% endif %}
                <div class="profile-card" id="profileCard">
                    {% if user.profile_picture %}
                    <img src="{{ user.profile_picture.url }}" class="profile-card-avatar" alt="Profile">
                    {% else %}
                    <img src="https://cdn-icons-png.flaticon.com/512/747/747376.png" class="profile-card-avatar" alt="Profile">
                    {% endif %}
                    <div class="profile-card-name">{{ user.full_name|default:user.username }}</div>
                    <div class="profile-card-role">{{ user.get_role_display }}</div>
                    <div class="profile-card-row">✉️ <span>{{ user.email }}</span></div>
                    {% if user.department %}<div class="profile-card-row">🏛️ <span>{{ user.department }}</span></div>{% endif %}
                    {% if user.class_section %}<div class="profile-card-row">🎓 <span>{{ user.class_section.class_no }}</span></div>{% endif %}
                    {% if user.assigned_block %}<div class="profile-card-row">🏢 <span>{{ user.assigned_block }}</span></div>{% endif %}
                    <hr class="profile-card-divider">
                    <div class="profile-card-row">
                        Email verified: <span>{{ user.is_email_verified|yesno:"✅ Yes,❌ No" }}</span>
                    </div>
                </div>
            </li>
        </ul>
    </nav>

    <!-- Django messages toast -->
    {% if messages %}
    <div id="django-toasts" style="position:fixed;top:70px;right:18px;z-index:8888;display:flex;flex-direction:column;gap:8px;max-width:380px;">
      {% for message in messages %}
      <div class="dj-toast dj-toast-{{ message.tags }}" style="background:#0f172a;border:1px solid rgba(255,255,255,.14);border-radius:12px;padding:12px 16px;font-size:13px;color:#e2e8f0;box-shadow:0 8px 32px rgba(0,0,0,.5);display:flex;align-items:flex-start;gap:10px;animation:fadeInToast .25s ease;">
        <span style="flex:1">{{ message }}</span>
        <button onclick="this.parentElement.remove()" style="background:none;border:none;color:#b0bec5;cursor:pointer;font-size:16px;line-height:1;padding:0;flex-shrink:0">&times;</button>
      </div>
      {% endfor %}
    </div>
    <style>
    @keyframes fadeInToast{from{opacity:0;transform:translateX(20px)}to{opacity:1;transform:translateX(0)}}
    .dj-toast-error,.dj-toast-warning{border-color:rgba(251,191,36,.30)!important;color:#fbbf24!important}
    .dj-toast-success{border-color:rgba(74,222,128,.28)!important;color:#4ade80!important}
    .dj-toast-info{border-color:rgba(99,102,241,.30)!important;color:#a5b4fc!important}
    </style>
    <script>
    (function(){
      var toasts = document.getElementById("django-toasts");
      if(!toasts) return;
      setTimeout(function(){
        var items = toasts.querySelectorAll(".dj-toast");
        items.forEach(function(t,i){
          setTimeout(function(){
            t.style.opacity="0"; t.style.transform="translateX(20px)";
            t.style.transition="all .4s";
            setTimeout(function(){t.remove();}, 400);
          }, i*400);
        });
      }, 4000);
    })();
    </script>
    {% endif %}

    <div class="container">

        <div class="card">
            <!-- Role label -->
            <div class="dash-role-label">
                {% block greeting %}
                    {% if user.role == 'maintenance' or user.is_superuser %}Maintenance Admin Dashboard
                    {% elif user.role == 'cr' %}CR Dashboard
                    {% else %}Student Dashboard{% endif %}
                {% endblock %}
            </div>

            <!-- Role-specific profile details (empty by default — overridden per-dashboard) -->
            {% block profile_details %}{% endblock %}

            <!-- Role-specific content -->
            {% block extra_content %}{% endblock %}
        </div>
    </div>

    <!-- Modal overlay (for action modals) -->
    <div id="messageModal" class="modal-overlay">
        <div class="modal-box">
            <div id="modalMessage" class="modal-message"></div>
            <button class="modal-close-btn" onclick="closeModal()">Close</button>
        </div>
    </div>

    <script>
    function showModal(msg) {
        const modal = document.getElementById('messageModal');
        const msgContainer = document.getElementById('modalMessage');
        msgContainer.innerHTML = msg;
        modal.style.display = 'flex';
        setTimeout(() => { modal.classList.add('show'); }, 10);
    }
    function closeModal() {
        const modal = document.getElementById('messageModal');
        modal.classList.remove('show');
        setTimeout(() => { modal.style.display = 'none'; }, 300);
    }
    window.onclick = function(event) {
        const modal = document.getElementById('messageModal');
        if (event.target == modal) { closeModal(); }
    }
    // Profile card toggle
    function toggleProfile() {
        const card = document.getElementById('profileCard');
        card.classList.toggle('open');
    }
    // Close profile card when clicking outside
    document.addEventListener('click', function(e) {
        const wrap = document.querySelector('.nav-avatar-wrap');
        if (wrap && !wrap.contains(e.target)) {
            document.getElementById('profileCard').classList.remove('open');
        }
    });
    </script>
    {% block extra_scripts %}{% endblock %}
</body>
</html>

```

---

### File: `login_backend/dashboard/templates/cr_management.html`

```html
{% extends 'base_dashboard.html' %}
{% block title %}CR & Section Management{% endblock %}

{% block extra_head %}
<style>
    .card {
        max-width: 900px !important;
    }

    .section-picker {
        display: grid;
        grid-template-columns: repeat(auto-fill, minmax(260px, 1fr));
        gap: 16px;
        margin-top: 20px
    }

    .section-tile {
        background: rgba(255, 255, 255, .06);
        border: 1px solid rgba(255, 255, 255, .10);
        border-radius: 14px;
        padding: 18px 20px;
        text-decoration: none;
        display: block;
        transition: all .2s;
        cursor: pointer
    }

    .section-tile:hover {
        background: rgba(255, 255, 255, .10);
        border-color: rgba(255, 255, 255, .22);
        transform: translateY(-2px)
    }

    .stile-name {
        font-size: 18px;
        font-weight: 800;
        color: #f1f5f9;
        margin-bottom: 8px
    }

    .stile-row {
        font-size: 12px;
        color: #b0bec5;
        margin-bottom: 4px;
        display: flex;
        align-items: center;
        gap: 6px
    }

    .stile-row .val {
        color: #c9d1d9;
        font-weight: 500
    }

    .stile-classroom {
        display: inline-block;
        background: rgba(99, 102, 241, .12);
        border: 1px solid rgba(99, 102, 241, .25);
        border-radius: 8px;
        padding: 2px 10px;
        font-size: 11px;
        color: #a5b4fc;
        margin-top: 6px
    }

    .stile-no-classroom {
        display: inline-block;
        background: rgba(251, 191, 36, .08);
        border: 1px solid rgba(251, 191, 36, .20);
        border-radius: 8px;
        padding: 2px 10px;
        font-size: 11px;
        color: #fbbf24;
        margin-top: 6px
    }

    .cr-pip {
        display: inline-block;
        background: rgba(74, 222, 128, .10);
        border: 1px solid rgba(74, 222, 128, .22);
        border-radius: 6px;
        padding: 1px 8px;
        font-size: 11px;
        color: #4ade80;
        margin-right: 4px
    }

    .btn-sm {
        background: rgba(255, 255, 255, .08);
        border: 1px solid rgba(255, 255, 255, .14);
        border-radius: 8px;
        color: #e2e8f0;
        padding: 5px 14px;
        font-size: 12px;
        cursor: pointer;
        font-family: inherit;
        transition: all .2s
    }

    .btn-sm:hover {
        background: rgba(255, 255, 255, .16)
    }

    .btn-green-sm {
        background: rgba(74, 222, 128, .10);
        border-color: rgba(74, 222, 128, .25);
        color: #4ade80
    }

    .search-result-card {
        background: rgba(255, 255, 255, .05);
        border: 1px solid rgba(255, 255, 255, .10);
        border-radius: 12px;
        padding: 12px 16px;
        margin-bottom: 8px;
        display: flex;
        align-items: center;
        justify-content: space-between;
        gap: 10px;
        flex-wrap: wrap
    }

    .role-badge {
        font-size: 10px;
        font-weight: 700;
        text-transform: uppercase;
        border-radius: 6px;
        padding: 2px 8px
    }

    .role-student {
        background: rgba(148, 163, 184, .15);
        color: #c9d1d9
    }

    .role-cr {
        background: rgba(74, 222, 128, .12);
        color: #4ade80
    }

    .promote-form {
        display: flex;
        gap: 6px;
        flex-wrap: wrap;
        align-items: center
    }

    .promote-form select,
    .promote-form input {
        background: rgba(15, 23, 42, .65);
        border: 1px solid rgba(148, 163, 184, .28);
        border-radius: 8px;
        color: #e2e8f0;
        padding: 5px 10px;
        font-size: 11px;
        font-family: inherit;
        outline: none
    }
</style>
{% endblock %}

{% block extra_content %}
<div class="dashboard-details">
    <h1>CR &amp; Class Section Management</h1>
</div>

{% if messages %}
<div style="margin-bottom:16px;">
    {% for m in messages %}
    <div
        style="background:rgba(74,222,128,.08);border:1px solid rgba(74,222,128,.20);border-radius:10px;padding:10px 16px;margin-bottom:6px;font-size:13px;color:#4ade80;">
        {{ m }}</div>
    {% endfor %}
</div>
{% endif %}

{# Search #}
<div
    style="background:rgba(255,255,255,.05);border:1px solid rgba(255,255,255,.10);border-radius:14px;padding:20px;margin-bottom:24px;">
    <h2
        style="font-size:13px;font-weight:700;color:#c9d1d9;margin:0 0 12px;text-transform:uppercase;letter-spacing:.06em;">
        🔍 Search User</h2>
    <form method="get" style="display:flex;gap:10px;">
        <input name="q" value="{{ search_query }}" placeholder="Reg number, name or email…"
            style="background:rgba(15,23,42,.65);border:1px solid rgba(148,163,184,.28);border-radius:10px;color:#e2e8f0;padding:9px 14px;font-size:13px;font-family:inherit;outline:none;flex:1;">
        <button type="submit" class="btn-sm btn-green-sm" style="padding:8px 18px;">Search</button>
    </form>
    {% if search_query %}
    {% if search_results %}
    <div style="margin-top:14px;">
        {% for u in search_results %}
        <div class="search-result-card">
            <div>
                <strong style="color:#e2e8f0;font-size:13px;">{{ u.username }}</strong>
                {% if u.full_name %}<span style="color:#b0bec5;font-size:12px;"> — {{ u.full_name }}</span>{% endif %}
                <span class="role-badge role-{{ u.role }}">{{ u.role }}</span>
                {% if u.class_section %}<span style="color:#aab4c0;font-size:11px;margin-left:6px;">📌 {{ u.class_section.class_no }}</span>{% endif %}
            </div>
            <div style="display:flex;gap:8px;flex-wrap:wrap;align-items:center;">
                {% if u.role == 'student' %}
                <form method="post" action="{% url 'dashboard:promote_to_cr' u.username %}" class="promote-form">
                    {% csrf_token %}
                    <select name="section_id">
                        <option value="">— Section —</option>
                        {% for sec in all_sections %}<option value="{{ sec.id }}">{{ sec.class_no }}</option>{% endfor %}
                    </select>
                    <select name="cr_slot">
                        <option value="cr1">CR 1</option>
                        <option value="cr2">CR 2</option>
                    </select>
                    <button type="submit" class="btn-sm btn-green-sm">⬆ Promote</button>
                </form>
                {% endif %}
                {% if u.role == 'cr' %}
                <form method="post" action="{% url 'dashboard:demote_from_cr' u.username %}">
                    {% csrf_token %}
                    <button type="submit" class="btn-sm"
                        style="border-color:rgba(239,68,68,.3);color:#fca5a5;background:rgba(239,68,68,.10);">⬇
                        Demote</button>
                </form>
                {% endif %}
            </div>
        </div>
        {% endfor %}
    </div>
    {% else %}
    <p style="color:#b0bec5;font-size:13px;margin-top:10px;">No users found for "{{ search_query }}".</p>
    {% endif %}
    {% endif %}
</div>

{# Create Section #}
<div
    style="background:rgba(255,255,255,.05);border:1px solid rgba(255,255,255,.10);border-radius:14px;padding:20px;margin-bottom:24px;">
    <h2
        style="font-size:13px;font-weight:700;color:#c9d1d9;margin:0 0 12px;text-transform:uppercase;letter-spacing:.06em;">
        ➕ Create New Section</h2>
    <form method="post" action="{% url 'dashboard:create_class_section' %}" style="display:flex;gap:10px;">
        {% csrf_token %}
        <input name="class_no" placeholder="e.g. CSE-A, EEE-3, 2023-IT-B…"
            style="background:rgba(15,23,42,.65);border:1px solid rgba(148,163,184,.28);border-radius:10px;color:#e2e8f0;padding:9px 14px;font-size:13px;font-family:inherit;outline:none;flex:1;">
        <button type="submit" class="btn-sm btn-green-sm" style="padding:8px 18px;">Create</button>
    </form>
</div>

{# Section Picker Grid #}
<h2
    style="font-size:13px;font-weight:700;color:#c9d1d9;text-transform:uppercase;letter-spacing:.06em;margin-bottom:4px;">
    📋 Select a Section to Manage</h2>
{% if not all_sections %}
<p style="color:#aab4c0;font-size:13px;margin-top:8px;">No sections yet. Create one above.</p>
{% endif %}

<div class="section-picker">
    {% for section in all_sections %}
    <a href="{% url 'dashboard:cr_section_detail' section.id %}" class="section-tile">
        <div class="stile-name">{{ section.class_no }}</div>
        <div class="stile-row">
            <span>👥 Students:</span><span class="val">{{ section.students.count }}</span>
        </div>
        <div class="stile-row">
            <span>CR1:</span>
            <span class="val">{% if section.cr %}{{ section.cr.username }}{% else %}—{% endif %}</span>
        </div>
        <div class="stile-row">
            <span>CR2:</span>
            <span class="val">{% if section.cr2 %}{{ section.cr2.username }}{% else %}—{% endif %}</span>
        </div>
        {% if section.assigned_classroom %}
        <span class="stile-classroom">🚪 {{ section.assigned_classroom.name }}</span>
        {% else %}
        <span class="stile-no-classroom">No classroom assigned</span>
        {% endif %}
    </a>
    {% endfor %}
</div>
{% endblock %}
```

---

### File: `login_backend/dashboard/templates/maintenance_dashboard.html`

```html
{% extends 'base_dashboard.html' %}

{% block title %}Maintenance Dashboard – {{ user.username }}{% endblock %}

{% block extra_head %}
<style>
    /* ─────────────────────────────────────────────
       Maintenance Dashboard — Section Cards
    ───────────────────────────────────────────── */

    /* Override the base card to be wider for dashboard */
    .card {
        max-width: 900px !important;
    }

    /* Each section inside the dashboard card */
    .maint-section {
        margin-bottom: 28px;
        padding: 24px;
        background: rgba(255, 255, 255, 0.04);
        border: 1px solid rgba(255, 255, 255, 0.08);
        border-radius: 18px;
        transition: border-color 0.2s ease;
    }

    .maint-section:last-child {
        margin-bottom: 0;
    }

    .maint-section:hover {
        border-color: rgba(255, 255, 255, 0.14);
    }

    /* Section heading */
    .maint-section-title {
        font-size: 12px;
        font-weight: 700;
        color: #c9d1d9;
        text-transform: uppercase;
        letter-spacing: 0.08em;
        margin-bottom: 16px;
        padding-bottom: 10px;
        border-bottom: 1px solid rgba(255, 255, 255, 0.07);
    }

    /* ─────────────────────────────────────────────
       Quick Action Buttons — top row
    ───────────────────────────────────────────── */
    .action-btn-grid {
        display: flex;
        flex-wrap: wrap;
        gap: 10px;
        margin-top: 6px;
    }

    .action-btn {
        display: inline-flex;
        align-items: center;
        gap: 7px;
        background: rgba(255, 255, 255, 0.07);
        border: 1px solid rgba(255, 255, 255, 0.12);
        border-radius: 12px;
        padding: 10px 18px;
        color: #e2e8f0;
        font-size: 13px;
        font-weight: 500;
        cursor: pointer;
        text-decoration: none;
        transition: all 0.2s ease;
        white-space: nowrap;
        font-family: inherit;
    }

    .action-btn:hover {
        background: rgba(255, 255, 255, 0.14);
        border-color: rgba(255, 255, 255, 0.24);
        color: #ffffff;
        box-shadow: 0 4px 18px rgba(0, 0, 0, 0.35);
        transform: translateY(-1px);
    }

    .action-btn .btn-icon {
        font-size: 15px;
        line-height: 1;
    }

    /* Primary version (white fill) */
    .action-btn.primary {
        background: #ffffff;
        color: #0f172a;
        border-color: transparent;
        font-weight: 700;
    }

    .action-btn.primary:hover {
        background: #f1f5f9;
        box-shadow: 0 0 22px rgba(255, 255, 255, 0.25);
        transform: scale(1.02) translateY(0);
    }

    /* Blue accent button */
    .action-btn.accent {
        background: rgba(59, 130, 246, 0.12);
        color: #93c5fd;
        border-color: rgba(59, 130, 246, 0.22);
    }

    .action-btn.accent:hover {
        background: rgba(59, 130, 246, 0.24);
        color: #bfdbfe;
        border-color: rgba(59, 130, 246, 0.40);
        box-shadow: 0 4px 16px rgba(59, 130, 246, 0.22);
    }

    /* ─────────────────────────────────────────────
       Classroom list (My Classrooms section)
    ───────────────────────────────────────────── */
    .classroom-list {
        list-style: none;
        margin: 0;
        padding: 0;
        display: flex;
        flex-direction: column;
        gap: 10px;
    }

    .classroom-list li {
        display: flex;
        align-items: center;
        justify-content: space-between;
        flex-wrap: wrap;
        gap: 10px;
        padding: 14px 18px;
        background: rgba(255, 255, 255, 0.04);
        border: 1px solid rgba(255, 255, 255, 0.08);
        border-radius: 12px;
        font-size: 14px;
        color: #e2e8f0;
        transition: background 0.2s ease;
    }

    .classroom-list li:hover {
        background: rgba(255, 255, 255, 0.07);
    }

    .classroom-name {
        display: flex;
        flex-direction: column;
        gap: 2px;
    }

    .classroom-name strong {
        color: #f1f5f9;
        font-size: 14px;
        font-weight: 600;
    }

    .classroom-name span {
        color: #b0bec5;
        font-size: 12px;
    }

    /* ─────────────────────────────────────────────
       Map Selector (cascading dropdowns)
    ───────────────────────────────────────────── */
    .map-selector-grid {
        display: flex;
        flex-wrap: wrap;
        gap: 12px;
        align-items: flex-end;
        margin-top: 10px;
    }

    .map-selector-grid .select-group {
        flex: 1;
        min-width: 160px;
        display: flex;
        flex-direction: column;
        gap: 6px;
    }

    .map-selector-grid label {
        font-size: 11px;
        font-weight: 600;
        text-transform: uppercase;
        letter-spacing: 0.07em;
        color: #b0bec5;
    }

    .themed-select {
        background: rgba(15, 23, 42, 0.65);
        border: 1px solid rgba(148, 163, 184, 0.30);
        border-radius: 12px;
        color: #e2e8f0;
        padding: 11px 14px;
        font-size: 13px;
        font-family: inherit;
        outline: none;
        cursor: pointer;
        transition: border-color 0.2s ease, box-shadow 0.2s ease;
        appearance: none;
        -webkit-appearance: none;
        /* Custom dropdown arrow */
        background-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='12' height='7' viewBox='0 0 12 7'%3E%3Cpath d='M1 1l5 5 5-5' stroke='%2364748b' stroke-width='1.8' fill='none' stroke-linecap='round' stroke-linejoin='round'/%3E%3C/svg%3E");
        background-repeat: no-repeat;
        background-position: right 12px center;
        padding-right: 34px;
    }

    .themed-select:focus {
        border-color: rgba(255, 255, 255, 0.35);
        box-shadow: 0 0 0 3px rgba(255, 255, 255, 0.05);
    }

    .themed-select option {
        background: #1e293b;
        color: #e2e8f0;
    }

    /* ─────────────────────────────────────────────
       Create Infrastructure — 3-column forms
    ───────────────────────────────────────────── */
    .infra-forms-grid {
        display: flex;
        flex-wrap: wrap;
        gap: 16px;
        margin-top: 14px;
    }

    .infra-form-card {
        flex: 1;
        min-width: 200px;
        background: rgba(255, 255, 255, 0.03);
        border: 1px solid rgba(255, 255, 255, 0.07);
        border-radius: 14px;
        padding: 18px;
        display: flex;
        flex-direction: column;
        gap: 10px;
    }

    .infra-form-title {
        font-size: 13px;
        font-weight: 600;
        color: #e2e8f0;
        margin-bottom: 2px;
    }

    .themed-input {
        width: 100%;
        background: rgba(15, 23, 42, 0.65);
        border: 1px solid rgba(148, 163, 184, 0.25);
        border-radius: 10px;
        color: #e2e8f0;
        padding: 10px 12px;
        font-size: 13px;
        font-family: inherit;
        outline: none;
        transition: border-color 0.2s ease, box-shadow 0.2s ease;
        box-sizing: border-box;
    }

    .themed-input::placeholder {
        color: #aab4c0;
    }

    .themed-input:focus {
        border-color: rgba(255, 255, 255, 0.32);
        box-shadow: 0 0 0 3px rgba(255, 255, 255, 0.04);
    }

    /* Checkbox row */
    .check-row {
        display: flex;
        align-items: center;
        gap: 8px;
        font-size: 13px;
        color: #c9d1d9;
        cursor: pointer;
        user-select: none;
    }

    .check-row input[type="checkbox"] {
        width: 15px;
        height: 15px;
        accent-color: #3b82f6;
        cursor: pointer;
    }

    /* Submit button inside form cards */
    .infra-submit-btn {
        width: 100%;
        background: rgba(255, 255, 255, 0.10);
        border: 1px solid rgba(255, 255, 255, 0.18);
        border-radius: 10px;
        color: #f1f5f9;
        padding: 10px 16px;
        font-size: 13px;
        font-weight: 600;
        cursor: pointer;
        font-family: inherit;
        transition: all 0.2s ease;
        margin-top: 4px;
    }

    .infra-submit-btn:hover {
        background: rgba(255, 255, 255, 0.20);
        border-color: rgba(255, 255, 255, 0.30);
        box-shadow: 0 4px 16px rgba(0, 0, 0, 0.30);
        color: #ffffff;
    }

    /* Empty state text */
    .empty-state {
        font-size: 13px;
        color: #aab4c0;
        padding: 14px 0;
        font-style: italic;
    }

    /* Stat badge on Responsibilities */
    .stat-pill {
        display: inline-block;
        background: rgba(59, 130, 246, 0.12);
        border: 1px solid rgba(59, 130, 246, 0.22);
        border-radius: 20px;
        padding: 4px 14px;
        font-size: 12px;
        color: #93c5fd;
        font-weight: 600;
        margin-bottom: 20px;
    }

    /* ─────────────────────────────────────────────
       Feature Cards — Section 1 (Responsibilities)
    ───────────────────────────────────────────── */
    .feature-cards-grid {
        display: grid;
        grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
        gap: 14px;
        margin-top: 4px;
    }

    .feature-card {
        position: relative;
        display: flex;
        flex-direction: column;
        gap: 10px;
        padding: 22px 20px 18px;
        border-radius: 18px;
        border: 1px solid rgba(255, 255, 255, 0.09);
        background: rgba(255, 255, 255, 0.04);
        text-decoration: none;
        cursor: pointer;
        overflow: hidden;
        transition: transform 0.22s ease, box-shadow 0.22s ease, border-color 0.22s ease, background 0.22s ease;
    }

    .feature-card::before {
        content: '';
        position: absolute;
        inset: 0;
        opacity: 0;
        transition: opacity 0.22s ease;
        border-radius: inherit;
    }

    .feature-card:hover {
        transform: translateY(-3px);
        box-shadow: 0 12px 40px rgba(0, 0, 0, 0.5);
        border-color: rgba(255, 255, 255, 0.18);
        background: rgba(255, 255, 255, 0.07);
    }

    .feature-card:hover::before { opacity: 1; }

    /* Individual card accent colours */
    .feature-card.fc-blue {
        background: rgba(59, 130, 246, 0.07);
        border-color: rgba(59, 130, 246, 0.20);
    }
    .feature-card.fc-blue::before {
        background: linear-gradient(135deg, rgba(59,130,246,0.12) 0%, transparent 60%);
    }
    .feature-card.fc-blue:hover {
        border-color: rgba(59, 130, 246, 0.40);
        background: rgba(59, 130, 246, 0.13);
        box-shadow: 0 12px 40px rgba(59, 130, 246, 0.18);
    }

    .feature-card.fc-purple {
        background: rgba(139, 92, 246, 0.07);
        border-color: rgba(139, 92, 246, 0.20);
    }
    .feature-card.fc-purple::before {
        background: linear-gradient(135deg, rgba(139,92,246,0.12) 0%, transparent 60%);
    }
    .feature-card.fc-purple:hover {
        border-color: rgba(139, 92, 246, 0.40);
        background: rgba(139, 92, 246, 0.13);
        box-shadow: 0 12px 40px rgba(139, 92, 246, 0.18);
    }

    .feature-card.fc-amber {
        background: rgba(251, 191, 36, 0.06);
        border-color: rgba(251, 191, 36, 0.18);
    }
    .feature-card.fc-amber::before {
        background: linear-gradient(135deg, rgba(251,191,36,0.10) 0%, transparent 60%);
    }
    .feature-card.fc-amber:hover {
        border-color: rgba(251, 191, 36, 0.38);
        background: rgba(251, 191, 36, 0.11);
        box-shadow: 0 12px 40px rgba(251, 191, 36, 0.15);
    }

    .feature-card-icon {
        font-size: 28px;
        line-height: 1;
        margin-bottom: 2px;
    }

    .feature-card-title {
        font-size: 14px;
        font-weight: 700;
        color: #f1f5f9;
        letter-spacing: 0.01em;
    }

    .feature-card-desc {
        font-size: 12px;
        color: #94a3b8;
        line-height: 1.55;
        flex: 1;
    }

    .feature-card-cta {
        display: inline-flex;
        align-items: center;
        gap: 5px;
        font-size: 12px;
        font-weight: 600;
        margin-top: 4px;
        transition: gap 0.2s ease;
    }

    .feature-card:hover .feature-card-cta { gap: 9px; }

    .fc-blue  .feature-card-cta { color: #93c5fd; }
    .fc-purple .feature-card-cta { color: #c4b5fd; }
    .fc-amber  .feature-card-cta { color: #fde68a; }
</style>
{% endblock %}

{% block extra_content %}

{# ── Section 1: Responsibilities ── #}
<div class="maint-section">
    <div class="maint-section-title">Your Responsibilities</div>
    <span class="stat-pill">📁 {{ assigned_classrooms_count|default:"0" }} Classroom{{ assigned_classrooms_count|pluralize }} Assigned</span>

    <div class="feature-cards-grid">

        {# — Priority Reports Card — #}
        <a href="{% url 'reports:admin_reports' %}" class="feature-card fc-blue" style="text-decoration:none;">
            <div class="feature-card-icon">📋</div>
            <div class="feature-card-title">Priority Reports</div>
            <div class="feature-card-desc">Review and act on submitted fault reports, sorted by urgency and exam-hall priority.</div>
            <div class="feature-card-cta">View Reports &rarr;</div>
        </a>

        {# — Manage CRs Card — #}
        <a href="{% url 'dashboard:cr_management' %}" class="feature-card fc-purple" style="text-decoration:none;">
            <div class="feature-card-icon">👥</div>
            <div class="feature-card-title">Manage CRs &amp; Sections</div>
            <div class="feature-card-desc">Add or remove Class Representatives, assign sections, and oversee student groupings.</div>
            <div class="feature-card-cta">Open Manager &rarr;</div>
        </a>

        {# — Transfer Classroom Card — #}
        <div class="feature-card fc-amber" onclick="document.getElementById('transferModal').style.display='flex'" style="cursor:pointer;">
            <div class="feature-card-icon">🔄</div>
            <div class="feature-card-title">Transfer Classroom</div>
            <div class="feature-card-desc">Reassign one of your classrooms to another maintenance admin or clear the assignment.</div>
            <div class="feature-card-cta">Transfer Now &rarr;</div>
        </div>

    </div>
</div>

{# ── Section 2: My Classrooms ── #}
<div class="maint-section">
    <div class="maint-section-title">My Classrooms</div>
    {% if my_classrooms %}
    <ul class="classroom-list">
        {% for classroom in my_classrooms %}
        <li>
            <div class="classroom-name">
                <strong>{{ classroom.name }}</strong>
                <span>{{ classroom.floor.building.name }} &mdash; {{ classroom.floor.number }}</span>
            </div>
            <a href="{% url 'infrastructure:map_editor' classroom.pk %}" class="action-btn primary">
                <span class="btn-icon">🗺️</span> Edit Map
            </a>
        </li>
        {% endfor %}
    </ul>
    {% else %}
    <p class="empty-state">No classrooms assigned to you yet. Create one below and it will appear here.</p>
    {% endif %}
</div>

{# ── Section 3: Open Map by Selector ── #}
<div class="maint-section">
    <div class="maint-section-title">Open Classroom Map</div>
    <p style="font-size:13px; color:#b0bec5; margin-bottom:14px;">Filter by building and floor, then pick a classroom to
        open in the map editor.</p>

    <div class="map-selector-grid">
        <div class="select-group">
            <label for="buildingSelect">Building</label>
            <select id="buildingSelect" class="themed-select">
                <option value="">— all buildings —</option>
                {% for b in my_buildings %}
                <option value="{{ b.id }}">{{ b.name }}</option>
                {% endfor %}
            </select>
        </div>

        <div class="select-group">
            <label for="floorSelect">Floor</label>
            <select id="floorSelect" class="themed-select">
                <option value="">— all floors —</option>
                {% for f in my_floors %}
                <option value="{{ f.id }}" data-building="{{ f.building.id }}">
                    {{ f.building.name }} – {{ f.number }}
                </option>
                {% endfor %}
            </select>
        </div>

        <div class="select-group">
            <label for="classSelect">Classroom</label>
            <select id="classSelect" class="themed-select">
                <option value="">— pick a classroom —</option>
                {% for c in my_classrooms %}
                <option value="{{ c.id }}" data-floor="{{ c.floor.id }}">
                    {{ c.name }} ({{ c.floor.building.name }} – {{ c.floor.number }})
                </option>
                {% endfor %}
            </select>
        </div>

        <div class="select-group" style="min-width:unset; flex:0;">
            <label style="visibility:hidden; font-size:11px;">open</label>
            <button class="action-btn primary" onclick="openSelectedClassroomMap()" style="white-space:nowrap;">
                <span class="btn-icon">🗺️</span> Open Map
            </button>
        </div>
    </div>

    <script>
        (function () {
            const buildingSelect = document.getElementById('buildingSelect');
            const floorSelect = document.getElementById('floorSelect');
            const classSelect = document.getElementById('classSelect');

            const allFloors = Array.from(floorSelect.options)
                .filter(o => o.value)
                .map(o => ({
                    value: o.value,
                    text: o.text,
                    building: o.getAttribute('data-building')
                }));

            const allClasses = Array.from(classSelect.options)
                .filter(o => o.value)
                .map(o => ({
                    value: o.value,
                    text: o.text,
                    floor: o.getAttribute('data-floor')
                }));

            function rebuildSelect(selectEl, placeholderText, items) {
                selectEl.innerHTML = '';
                const placeholder = document.createElement('option');
                placeholder.value = '';
                placeholder.textContent = placeholderText;
                selectEl.appendChild(placeholder);
                items.forEach(item => {
                    const opt = document.createElement('option');
                    opt.value = item.value;
                    opt.textContent = item.text;
                    selectEl.appendChild(opt);
                });
            }

            function filterFloors() {
                const bId = buildingSelect.value;
                const filtered = !bId ? allFloors : allFloors.filter(f => f.building === bId);
                rebuildSelect(floorSelect, '— all floors —', filtered);
                rebuildSelect(classSelect, '— pick a classroom —', []);
            }

            function filterClasses() {
                const fId = floorSelect.value;
                const filtered = !fId ? [] : allClasses.filter(c => c.floor === fId);
                rebuildSelect(classSelect, '— pick a classroom —', filtered);
            }

            buildingSelect.addEventListener('change', filterFloors);
            floorSelect.addEventListener('change', filterClasses);

            window.openSelectedClassroomMap = function () {
                const clsId = classSelect.value;
                if (!clsId) { alert('Please select a classroom first.'); return; }
                window.location.href = '/map/edit/' + clsId + '/';
            };

            rebuildSelect(floorSelect, '— all floors —', []);
            rebuildSelect(classSelect, '— pick a classroom —', []);
        })();
    </script>
</div>

{# ── Section 4: Create Infrastructure ── #}
<div class="maint-section">
    <div class="maint-section-title">Create Infrastructure</div>
    <p style="font-size:13px; color:#b0bec5; margin-bottom:6px;">Add new buildings, floors, or classrooms to the system.
    </p>

    <div class="infra-forms-grid">

        {# — New Building — #}
        <form method="POST" action="{% url 'infrastructure:create_building' %}" class="infra-form-card">
            {% csrf_token %}
            <div class="infra-form-title">🏢 New Building</div>
            <input type="text" name="name" placeholder="Building name (e.g. Main Block)" required class="themed-input">
            <input type="text" name="short_code" placeholder="Short code (optional, e.g. MB)" class="themed-input">
            <input type="text" name="description" placeholder="Description (optional)" class="themed-input">
            <button type="submit" class="infra-submit-btn">+ Create Building</button>
        </form>

        {# — New Floor — #}
        <form method="POST" action="{% url 'infrastructure:create_floor' %}" class="infra-form-card">
            {% csrf_token %}
            <div class="infra-form-title">🏬 New Floor</div>
            <select name="building_id" required class="themed-select" style="width:100%;">
                <option value="">— choose building —</option>
                {% for b in buildings %}
                <option value="{{ b.id }}">{{ b.name }}</option>
                {% endfor %}
            </select>
            <input type="text" name="number" placeholder="Floor label (e.g. Ground, 1st, 2nd)" required
                class="themed-input">
            <input type="text" name="description" placeholder="Description (optional)" class="themed-input">
            <button type="submit" class="infra-submit-btn">+ Create Floor</button>
        </form>

        {# — New Classroom — #}
        <form method="POST" action="{% url 'infrastructure:create_classroom' %}" class="infra-form-card">
            {% csrf_token %}
            <div class="infra-form-title">🚪 New Classroom</div>
            <select id="newClassFloor" name="floor_id" required class="themed-select" style="width:100%;">
                <option value="">— choose floor —</option>
                {% for f in floors %}
                <option value="{{ f.id }}">{{ f.building.name }} – {{ f.number }}</option>
                {% endfor %}
            </select>
            <input type="text" name="name" placeholder="Classroom code (e.g. S-101, Lab-3)" required
                class="themed-input">
            <input type="number" name="capacity" placeholder="Seating capacity (optional)" class="themed-input">
            <label class="check-row">
                <input type="checkbox" name="is_exam_hall">
                Mark as exam hall (higher report priority)
            </label>
            <button type="submit" class="infra-submit-btn">+ Create Classroom</button>
        </form>

    </div>
</div>

{# ── Section 5: Reports Overview ── #}
<div class="maint-section">
    <div class="maint-section-title">📊 Reports Overview</div>

    <div style="display:flex; flex-wrap:wrap; gap:12px; margin-bottom:18px;">
        <div
            style="flex:1; min-width:120px; background:rgba(251,191,36,0.08); border:1px solid rgba(251,191,36,0.20); border-radius:14px; padding:14px 18px; text-align:center;">
            <div style="font-size:26px; font-weight:700; color:#fbbf24; line-height:1;">{{ pending_reports_count }}
            </div>
            <div
                style="font-size:11px; color:#b0bec5; text-transform:uppercase; letter-spacing:0.06em; margin-top:4px;">
                Pending Review</div>
        </div>
        <div
            style="flex:1; min-width:120px; background:rgba(248,113,113,0.08); border:1px solid rgba(248,113,113,0.20); border-radius:14px; padding:14px 18px; text-align:center;">
            <div style="font-size:26px; font-weight:700; color:#f87171; line-height:1;">{{ high_priority_count }}</div>
            <div
                style="font-size:11px; color:#b0bec5; text-transform:uppercase; letter-spacing:0.06em; margin-top:4px;">
                Exam Hall Reports</div>
        </div>
    </div>

    {% if pending_reports_count > 0 %}
    <div
        style="background:rgba(251,191,36,0.08); border:1px solid rgba(251,191,36,0.22); border-radius:12px; padding:10px 16px; font-size:13px; color:#fbbf24; font-weight:600; margin-bottom:16px;">
        ⚠️ {{ pending_reports_count }} report{{ pending_reports_count|pluralize }} waiting for your action.
    </div>
    {% endif %}

    <div class="action-btn-grid">
        <a href="{% url 'reports:admin_reports' %}" class="action-btn primary" style="text-decoration:none;">
            📋 View All Reports (Priority Board)
        </a>
    </div>
</div>

{% endblock %}

{% block extra_scripts %}
{# ── Transfer Classroom Modal ── #}
{# IMPORTANT: this must live in extra_scripts (outside .card) because      #}
{# .card has backdrop-filter which creates a stacking context that breaks   #}
{# position:fixed on any child — placing it here makes it a direct child    #}
{# of <body> so position:fixed correctly covers the full viewport.          #}
<div id="transferModal"
    style="display:none;position:fixed;inset:0;background:rgba(0,0,0,.75);z-index:9999;align-items:center;justify-content:center;">
    <div
        style="background:#0f172a;border:1px solid rgba(255,255,255,.12);border-radius:20px;padding:28px 32px;max-width:480px;width:90%;position:relative;">
        <button onclick="document.getElementById('transferModal').style.display='none'"
            style="position:absolute;top:12px;right:16px;background:none;border:none;color:#b0bec5;font-size:20px;cursor:pointer;">✕</button>
        <h2 style="font-size:16px;font-weight:700;color:#f1f5f9;margin:0 0 18px;">🔄 Transfer Classroom</h2>
        <p style="font-size:12px;color:#b0bec5;margin-bottom:18px;">Reassign one of your classrooms to another
            maintenance admin, or clear the assignment.</p>
        <form method="post" id="transferForm" action="" style="display:flex;flex-direction:column;gap:12px;">
            {% csrf_token %}
            <div>
                <label style="font-size:11px;color:#aab4c0;display:block;margin-bottom:5px;">Classroom</label>
                <select id="transferClassSelect" onchange="updateTransferAction()"
                    style="width:100%;background:rgba(15,23,42,.7);border:1px solid rgba(148,163,184,.25);border-radius:10px;color:#e2e8f0;padding:8px 12px;font-size:13px;font-family:inherit;outline:none;">
                    <option value="">— pick a classroom —</option>
                    {% for classroom in my_classrooms %}
                    <option value="{{ classroom.id }}">{{ classroom.name }} ({{ classroom.floor.building.name }})
                    </option>
                    {% endfor %}
                </select>
            </div>
            <div>
                <label style="font-size:11px;color:#aab4c0;display:block;margin-bottom:5px;">Transfer To (Admin)</label>
                <select name="new_admin_id"
                    style="width:100%;background:rgba(15,23,42,.7);border:1px solid rgba(148,163,184,.25);border-radius:10px;color:#e2e8f0;padding:8px 12px;font-size:13px;font-family:inherit;outline:none;">
                    <option value="">— Clear assignment (unassign) —</option>
                    {% for admin in all_admins %}
                    <option value="{{ admin.id }}">{{ admin.username }}{% if admin.full_name %} ({{ admin.full_name }}){% endif %}</option>
                    {% endfor %}
                </select>
            </div>
            <button type="submit"
                style="background:#fff;color:#0f172a;border:none;border-radius:10px;padding:10px;font-size:13px;font-weight:700;cursor:pointer;font-family:inherit;">Transfer</button>
        </form>
    </div>
</div>
<script>
    function updateTransferAction() {
        var id = document.getElementById('transferClassSelect').value;
        document.getElementById('transferForm').action = id ? '/reports/admin/transfer-classroom/' + id + '/' : '';
    }
    document.getElementById('transferModal').addEventListener('click', function(e) {
        if (e.target === this) this.style.display = 'none';
    });
    document.addEventListener('keydown', function(e) {
        if (e.key === 'Escape') document.getElementById('transferModal').style.display = 'none';
    });
</script>
{% endblock %}
```

---

### File: `login_backend/dashboard/templates/cr_section_detail.html`

```html
{% extends 'base_dashboard.html' %}
{% block title %}Section — {{ section.class_no }}{% endblock %}

{% block extra_head %}
<style>
    .card {
        max-width: 900px !important;
    }

    .back-link {
        display: inline-flex;
        align-items: center;
        gap: 7px;
        color: #b0bec5;
        font-size: 13px;
        text-decoration: none;
        margin-bottom: 20px;
        transition: color .2s
    }

    .back-link:hover {
        color: #c9d1d9
    }

    .detail-card {
        background: rgba(255, 255, 255, .06);
        border: 1px solid rgba(255, 255, 255, .10);
        border-radius: 16px;
        padding: 22px;
        margin-bottom: 20px
    }

    .detail-card h3 {
        font-size: 12px;
        font-weight: 700;
        text-transform: uppercase;
        letter-spacing: .06em;
        color: #aab4c0;
        margin: 0 0 14px;
        padding-bottom: 10px;
        border-bottom: 1px solid rgba(255, 255, 255, .07)
    }

    .cr-slot {
        display: flex;
        align-items: center;
        justify-content: space-between;
        gap: 10px;
        background: rgba(255, 255, 255, .04);
        border: 1px solid rgba(255, 255, 255, .08);
        border-radius: 10px;
        padding: 10px 14px;
        margin-bottom: 8px
    }

    .cr-info {
        font-size: 13px;
        color: #93c5fd;
        font-weight: 600
    }

    .cr-empty {
        font-size: 12px;
        color: #aab4c0;
        font-style: italic
    }

    .promote-form {
        display: flex;
        gap: 6px;
        flex-wrap: wrap;
        align-items: center
    }

    .promote-form input,
    .promote-form select,
    .assign-form select {
        background: rgba(15, 23, 42, .65);
        border: 1px solid rgba(148, 163, 184, .28);
        border-radius: 8px;
        color: #e2e8f0;
        padding: 6px 10px;
        font-size: 12px;
        font-family: inherit;
        outline: none
    }

    .assign-form {
        display: flex;
        gap: 8px;
        margin-top: 8px
    }

    .assign-form select {
        flex: 1
    }

    .btn-sm {
        background: rgba(255, 255, 255, .08);
        border: 1px solid rgba(255, 255, 255, .14);
        border-radius: 8px;
        color: #e2e8f0;
        padding: 5px 12px;
        font-size: 11px;
        cursor: pointer;
        font-family: inherit;
        white-space: nowrap;
        transition: all .2s
    }

    .btn-sm:hover {
        background: rgba(255, 255, 255, .16)
    }

    .btn-danger-sm {
        background: rgba(239, 68, 68, .12);
        border-color: rgba(239, 68, 68, .25);
        color: #fca5a5
    }

    .btn-green-sm {
        background: rgba(74, 222, 128, .10);
        border-color: rgba(74, 222, 128, .25);
        color: #4ade80
    }

    .slot-label {
        font-size: 10px;
        text-transform: uppercase;
        letter-spacing: .06em;
        color: #aab4c0;
        font-weight: 600;
        margin-bottom: 4px
    }

    .student-row {
        display: flex;
        align-items: center;
        justify-content: space-between;
        padding: 5px 0;
        font-size: 12px;
        color: #c9d1d9
    }

    .add-form {
        display: flex;
        gap: 8px;
        margin-top: 10px
    }

    .add-form input {
        background: rgba(15, 23, 42, .65);
        border: 1px solid rgba(148, 163, 184, .28);
        border-radius: 10px;
        color: #e2e8f0;
        padding: 7px 12px;
        font-size: 12px;
        font-family: inherit;
        outline: none;
        flex: 1
    }
</style>
{% endblock %}

{% block extra_content %}
<a href="{% url 'dashboard:cr_management' %}" class="back-link">← Back to all sections</a>
<div class="dashboard-details">
    <h1>Section: {{ section.class_no }}</h1>
</div>

{% if messages %}
<div style="margin-bottom:16px;">
    {% for m in messages %}
    <div
        style="background:rgba(74,222,128,.08);border:1px solid rgba(74,222,128,.20);border-radius:10px;padding:10px 16px;margin-bottom:6px;font-size:13px;color:#4ade80;">
        {{ m }}</div>
    {% endfor %}
</div>
{% endif %}

{# ── Assigned Classroom ── #}
<div class="detail-card">
    <h3>🚪 Assigned Classroom</h3>
    {% if section.assigned_classroom %}
    <div style="font-size:14px;font-weight:600;color:#a5b4fc;margin-bottom:12px;">
        {{ section.assigned_classroom.name }} — {{ section.assigned_classroom.floor.building.name }}, Floor {{ section.assigned_classroom.floor.number }}
    </div>
    {% else %}
    <div style="font-size:13px;color:#aab4c0;margin-bottom:12px;">No classroom assigned yet.</div>
    {% endif %}
    <form method="post" action="{% url 'dashboard:assign_classroom_to_section' section.id %}" class="assign-form">
        {% csrf_token %}
        <select name="classroom_id">
            <option value="">— Clear / Remove assignment —</option>
            {% for c in available_classrooms %}
            {% if section.assigned_classroom and section.assigned_classroom.id == c.id %}
            <option value="{{ c.id }}" selected>{{ c.name }} ({{ c.floor.building.name }})</option>
            {% else %}
            <option value="{{ c.id }}">{{ c.name }} ({{ c.floor.building.name }})</option>
            {% endif %}
            {% endfor %}
        </select>
        <button type="submit" class="btn-sm btn-green-sm">Save</button>
    </form>
    <p style="font-size:11px;color:#334155;margin-top:8px;">Only classrooms not already assigned to another section are
        shown here.</p>
</div>

{# ── CR Slots ── #}
<div class="detail-card">
    <h3>👤 Class Representatives</h3>

    <div class="slot-label">CR 1 (Primary)</div>
    <div class="cr-slot">
        {% if section.cr %}
        <div>
            <span class="cr-info">{{ section.cr.full_name|default:section.cr.username }}</span>
            <span style="color:#aab4c0;font-size:11px;margin-left:6px;">{{ section.cr.username }}</span>
        </div>
        <form method="post" action="{% url 'dashboard:demote_from_cr' section.cr.username %}">{% csrf_token %}<button
                type="submit" class="btn-sm btn-danger-sm">Demote</button></form>
        {% else %}
        <span class="cr-empty">No CR 1 assigned</span>
        {% endif %}
    </div>

    <div class="slot-label">CR 2 (Secondary)</div>
    <div class="cr-slot">
        {% if section.cr2 %}
        <div>
            <span class="cr-info">{{ section.cr2.full_name|default:section.cr2.username }}</span>
            <span style="color:#aab4c0;font-size:11px;margin-left:6px;">{{ section.cr2.username }}</span>
        </div>
        <form method="post" action="{% url 'dashboard:demote_from_cr' section.cr2.username %}">{% csrf_token %}<button
                type="submit" class="btn-sm btn-danger-sm">Demote</button></form>
        {% else %}
        <span class="cr-empty">No CR 2 assigned</span>
        {% endif %}
    </div>

    <div class="slot-label" style="margin-top:12px;">Promote a Student → CR</div>
    <form method="post" action="{% url 'dashboard:promote_to_cr' '__placeholder__' %}"
        id="promote-form-{{ section.id }}" class="promote-form" style="margin-top:6px;">
        {% csrf_token %}
        <input type="hidden" name="section_id" value="{{ section.id }}">
        <input name="username" placeholder="Reg No." style="width:130px;" id="promote-input-{{ section.id }}">
        <select name="cr_slot">
            <option value="cr1">CR 1</option>
            <option value="cr2">CR 2</option>
        </select>
        <button type="button" class="btn-sm btn-green-sm" onclick="submitPromote({{ section.id }})">⬆ Promote</button>
    </form>
</div>

{# ── Students ── #}
<div class="detail-card">
    <h3>🎓 Students ({{ section.students.count }})</h3>
    {% for student in section.students.all %}
    <div class="student-row">
        <span>{{ student.username }}{% if student.full_name %} — {{ student.full_name }}{% endif %}</span>
        <form method="post" action="{% url 'dashboard:remove_student_from_section' student.username %}"
            style="display:inline;">{% csrf_token %}<button type="submit" class="btn-sm btn-danger-sm"
                style="padding:3px 8px;">✕</button></form>
    </div>
    {% empty %}
    <p style="color:#aab4c0;font-size:12px;margin:4px 0;">No students yet.</p>
    {% endfor %}

    <form method="post" action="{% url 'dashboard:add_student_to_section' section.id %}" class="add-form"
        style="margin-top:14px;">
        {% csrf_token %}
        <input name="username" placeholder="Add student by Reg No.">
        <button type="submit" class="btn-sm btn-green-sm">+ Add</button>
    </form>
</div>

{# ── Delete ── #}
{% if not section.students.exists and not section.cr and not section.cr2 %}
<form method="post" action="{% url 'dashboard:delete_class_section' section.id %}">
    {% csrf_token %}
    <button type="submit" class="btn-sm btn-danger-sm" style="width:100%;padding:10px;"
        onclick="return confirm('Delete {{ section.class_no }}? This cannot be undone.')">🗑 Delete this Empty
        Section</button>
</form>
{% endif %}

<script>
    function submitPromote(id) {
        var form = document.getElementById('promote-form-' + id);
        var username = document.getElementById('promote-input-' + id).value.trim();
        if (!username) { alert('Enter a registration number.'); return; }
        form.action = form.action.replace('__placeholder__', username);
        form.submit();
    }
</script>
{% endblock %}
```

---

### File: `login_backend/dashboard/templates/cr_students.html`

```html
{% extends 'base_dashboard.html' %}
{% block title %}Students — {{ section.class_no }}</div>
{% endblock %}
{% block extra_head %}
<style>
  /* ── wide card for this page ── */
  .card {
    max-width: 900px !important;
  }

  .container {
    align-items: flex-start !important;
  }

  .back-link {
    display: inline-flex;
    align-items: center;
    gap: 7px;
    color: #b0bec5;
    font-size: 13px;
    text-decoration: none;
    margin-bottom: 20px;
    transition: color .2s
  }

  .back-link:hover {
    color: #c9d1d9
  }

  .add-form {
    display: flex;
    gap: 8px;
    margin-bottom: 20px;
    flex-wrap: wrap;
    align-items: center
  }

  .add-form input {
    flex: 1;
    min-width: 180px;
    background: rgba(15, 23, 42, .7);
    border: 1px solid rgba(148, 163, 184, .25);
    border-radius: 10px;
    color: #e2e8f0;
    padding: 9px 14px;
    font-size: 13px;
    font-family: inherit;
    outline: none
  }

  .add-form input:focus {
    border-color: rgba(99, 102, 241, .5)
  }

  .btn-add {
    background: #fff;
    color: #0f172a;
    border: none;
    border-radius: 10px;
    padding: 9px 20px;
    font-size: 13px;
    font-weight: 700;
    cursor: pointer;
    font-family: inherit;
    transition: all .2s;
    white-space: nowrap
  }

  .btn-add:hover {
    background: #f1f5f9;
    transform: scale(1.02)
  }

  .search-bar {
    display: flex;
    gap: 8px;
    margin-bottom: 16px
  }

  .search-bar input {
    flex: 1;
    background: rgba(15, 23, 42, .7);
    border: 1px solid rgba(148, 163, 184, .20);
    border-radius: 10px;
    color: #e2e8f0;
    padding: 8px 14px;
    font-size: 12px;
    font-family: inherit;
    outline: none
  }

  .search-bar button {
    background: rgba(255, 255, 255, .08);
    border: 1px solid rgba(255, 255, 255, .12);
    border-radius: 10px;
    color: #c9d1d9;
    padding: 8px 16px;
    font-size: 12px;
    cursor: pointer;
    font-family: inherit
  }

  .student-table {
    width: 100%;
    border-collapse: collapse;
    font-size: 13px
  }

  .student-table th {
    text-align: left;
    font-size: 11px;
    text-transform: uppercase;
    letter-spacing: .06em;
    color: #aab4c0;
    font-weight: 700;
    padding: 8px 12px;
    border-bottom: 1px solid rgba(255, 255, 255, .07)
  }

  .student-table td {
    padding: 10px 12px;
    border-bottom: 1px solid rgba(255, 255, 255, .05);
    color: #e2e8f0;
    vertical-align: middle
  }

  .student-table tr:hover td {
    background: rgba(255, 255, 255, .03)
  }

  .dept-tag {
    display: inline-block;
    background: rgba(99, 102, 241, .12);
    border: 1px solid rgba(99, 102, 241, .22);
    border-radius: 6px;
    padding: 1px 8px;
    font-size: 11px;
    color: #a5b4fc
  }

  .remove-btn {
    background: rgba(239, 68, 68, .10);
    border: 1px solid rgba(239, 68, 68, .22);
    border-radius: 8px;
    color: #f87171;
    padding: 4px 12px;
    font-size: 11px;
    cursor: pointer;
    font-family: inherit;
    transition: all .2s
  }

  .remove-btn:hover {
    background: rgba(239, 68, 68, .20)
  }

  .maint-section {
    background: rgba(255, 255, 255, .03);
    border: 1px solid rgba(255, 255, 255, .07);
    border-radius: 16px;
    padding: 20px;
    margin-bottom: 20px
  }

  .maint-section-title {
    font-size: 11px;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: .07em;
    color: #6366f1;
    margin-bottom: 16px;
    padding-bottom: 10px;
    border-bottom: 1px solid rgba(255, 255, 255, .07)
  }

  .student-table-wrap {
    overflow-x: auto;
    width: 100%;
  }

  .student-table {
    width: 100%;
    min-width: 500px;
    border-collapse: collapse;
    font-size: 13px;
  }

  .maint-section {
    overflow: hidden;
  }
</style>
{% endblock %}
{% block profile_details %}{% endblock %}
{% block extra_content %}
<a href="{% url 'dashboard:cr' %}" class="back-link">← Back to CR Dashboard</a>
<div class="dashboard-details">
  <h1>{{ section.class_no }} — Students</h1>
</div>

{% if assigned_classroom %}
<div
  style="background:rgba(74,222,128,.08);border:1px solid rgba(74,222,128,.20);border-radius:10px;padding:10px 16px;margin-bottom:18px;font-size:13px;color:#4ade80;">
  🚪 Assigned Classroom: <strong>{{ assigned_classroom.name }}</strong> — {{ assigned_classroom.floor.building.name }}
</div>
{% endif %}

{# ── Add Student ── #}
<div class="maint-section">
  <div class="maint-section-title">➕ Add Student by Reg Number</div>
  <form method="post" action="{% url 'dashboard:cr_add_student' %}" class="add-form">
    {% csrf_token %}
    <input name="reg_no" placeholder="Enter student Reg Number to add…" value="" required autocomplete="off">
    <button type="submit" class="btn-add">+ Add Student</button>
  </form>

  {# ── Search ── #}
</div>
<div class="maint-section">
  <form method="get" class="search-bar">
    <input name="q" value="{{ search_q }}" placeholder="Search by reg no / name / email…">
    <button type="submit">Search</button>
    {% if search_q %}<a href="{% url 'dashboard:cr_students' %}"
      style="display:inline-block;padding:8px 12px;border-radius:10px;background:rgba(255,255,255,.06);border:1px solid rgba(255,255,255,.10);color:#b0bec5;font-size:12px;text-decoration:none;">✕
      Clear</a>{% endif %}
  </form>

  <p style="font-size:12px;color:#aab4c0;margin-bottom:12px;">{{ students|length }} student{{ students|length|pluralize }} {% if search_q %}matching "{{ search_q }}"{% else %}enrolled{% endif %}</p>

  {% if students %}
  <table class="student-table">
    <thead>
      <tr>
        <th>#</th>
        <th>Reg No.</th>
        <th>Full Name</th>
        <th>Email</th>
        <th>Department</th>
        <th>Action</th>
      </tr>
    </thead>
    <tbody>
      {% for s in students %}
      <tr>
        <td style="color:#aab4c0">{{ forloop.counter }}</td>
        <td style="font-weight:600;color:#e2e8f0">{{ s.username }}</td>
        <td style="color:#c9d1d9">{{ s.full_name|default:"—" }}</td>
        <td style="color:#b0bec5;font-size:12px">{{ s.email }}</td>
        <td>{% if s.department %}<span class="dept-tag">{{ s.department }}</span>{% else %}—{% endif %}</td>
        <td>
          {% if s.role != 'cr' %}
          <form method="post" action="{% url 'dashboard:cr_remove_student' s.username %}"
            onsubmit="return confirm('Remove {{ s.username }} from your section?');" style="display:inline">
            {% csrf_token %}
            <button type="submit" class="remove-btn">Remove</button>
          </form>
          {% else %}
          <span style="font-size:11px;color:#fbbf24">CR — demote via admin</span>
          {% endif %}
        </td>
      </tr>
      {% endfor %}
    </tbody>
  </table>
  {% else %}
  <p style="color:#aab4c0;font-size:13px;font-style:italic;padding:20px 0;">
    {% if search_q %}No students match "{{ search_q }}".{% else %}No students enrolled yet. Add one above.{% endif %}
  </p>
  {% endif %}
  {% endblock %}
```

---

### File: `login_backend/dashboard/templates/map_editor.html`

```html
<!DOCTYPE html>
<html lang="en">

<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no">
    <title>ClassMap – Map Editor</title>

    <script src="https://cdnjs.cloudflare.com/ajax/libs/fabric.js/5.3.0/fabric.min.js"></script>
    <script src="https://cdnjs.cloudflare.com/ajax/libs/jspdf/2.5.1/jspdf.umd.min.js"></script>
    <link rel="preconnect" href="https://fonts.googleapis.com">
    <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
    <link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap" rel="stylesheet">

    <style>
        * {
            margin: 0;
            padding: 0;
            box-sizing: border-box;
            font-family: 'Inter', 'Segoe UI', Roboto, sans-serif;
        }

        /* ── Background with blobs matching main site ── */
        body {
            height: 100dvh;
            background: #233d4c;
            color: #ffffff;
            display: flex;
            flex-direction: column;
            overflow: hidden;
            touch-action: none;
            position: relative;
        }

        body::before,
        body::after {
            content: '';
            position: fixed;
            width: 500px;
            height: 500px;
            border-radius: 50%;
            filter: blur(100px);
            z-index: 0;
            opacity: 0.35;
            pointer-events: none;
        }

        body::before {
            top: -10%;
            left: -5%;
            background: radial-gradient(circle, #3b82f6 0%, transparent 70%);
        }

        body::after {
            bottom: -10%;
            right: -5%;
            background: radial-gradient(circle, #6366f1 0%, transparent 70%);
        }

        /* ── Navbar ── */
        .navbar {
            position: fixed;
            top: 0;
            left: 0;
            right: 0;
            z-index: 100;
            background: rgba(255, 255, 255, 0.06);
            backdrop-filter: blur(20px);
            -webkit-backdrop-filter: blur(20px);
            border-bottom: 1px solid rgba(255, 255, 255, 0.10);
            padding: 8px 14px;
            display: flex;
            flex-wrap: wrap;
            gap: 6px;
            justify-content: center;
            align-items: center;
        }

        /* ── Main canvas area ── */
        .main {
            flex: 1;
            padding: 56px 4px 68px;
            display: flex;
            align-items: center;
            justify-content: center;
            background: transparent;
            overflow: hidden;
            position: relative;
            z-index: 1;
        }

        .canvas {
            width: 100%;
            height: 100%;
            border: 1px solid rgba(255, 255, 255, 0.12);
            border-radius: 14px;
            background: rgba(255, 255, 255, 0.04);
            backdrop-filter: blur(6px);
            overflow: hidden;
            display: flex;
            align-items: center;
            justify-content: center;
            touch-action: none;
            box-shadow: 0 8px 32px rgba(0, 0, 0, 0.5);
        }

        canvas {
            max-width: 100%;
            max-height: 100%;
            touch-action: none;
            border-radius: 10px;
        }

        /* ── Bottom dock ── */
        .dock {
            position: fixed;
            bottom: 0;
            left: 0;
            right: 0;
            z-index: 100;
            background: rgba(255, 255, 255, 0.06);
            backdrop-filter: blur(20px);
            -webkit-backdrop-filter: blur(20px);
            border-top: 1px solid rgba(255, 255, 255, 0.10);
            padding: 8px 14px;
            display: flex;
            flex-wrap: wrap;
            gap: 6px;
            justify-content: center;
            align-items: center;
        }

        /* ── Base button style (glass) ── */
        button {
            background: rgba(255, 255, 255, 0.10);
            color: #e2e8f0;
            border: 1px solid rgba(255, 255, 255, 0.16);
            padding: 7px 13px;
            border-radius: 10px;
            font-size: 13px;
            font-weight: 500;
            cursor: pointer;
            white-space: nowrap;
            transition: all 0.2s ease;
            letter-spacing: 0.02em;
        }

        button:hover {
            background: rgba(255, 255, 255, 0.20);
            border-color: rgba(255, 255, 255, 0.30);
            color: #ffffff;
            box-shadow: 0 4px 16px rgba(0, 0, 0, 0.3);
        }

        /* ── Save button (primary – white fill) ── */
        button.btn-save {
            background: #ffffff;
            color: #0f172a;
            border: none;
            font-weight: 700;
            padding: 7px 18px;
        }

        button.btn-save:hover {
            background: #f1f5f9;
            box-shadow: 0 0 20px rgba(255, 255, 255, 0.25);
            transform: scale(1.02);
        }

        /* ── Danger button (delete/clear) ── */
        button.btn-danger {
            background: rgba(248, 113, 113, 0.15);
            color: #f87171;
            border: 1px solid rgba(248, 113, 113, 0.30);
        }

        button.btn-danger:hover {
            background: rgba(248, 113, 113, 0.28);
            box-shadow: 0 4px 14px rgba(248, 113, 113, 0.25);
            color: #fca5a5;
        }

        /* ── Back button (subdued) ── */
        button.btn-back {
            background: rgba(148, 163, 184, 0.12);
            color: #c9d1d9;
            border: 1px solid rgba(148, 163, 184, 0.20);
            font-size: 12px;
            padding: 6px 12px;
        }

        button.btn-back:hover {
            background: rgba(148, 163, 184, 0.22);
            color: #e2e8f0;
        }

        /* ── Dock add-buttons (slightly accented) ── */
        .dock button {
            background: rgba(59, 130, 246, 0.12);
            color: #93c5fd;
            border: 1px solid rgba(59, 130, 246, 0.22);
        }

        .dock button:hover {
            background: rgba(59, 130, 246, 0.25);
            color: #bfdbfe;
            border-color: rgba(59, 130, 246, 0.40);
            box-shadow: 0 4px 16px rgba(59, 130, 246, 0.20);
        }

        /* ── Zoom display ── */
        #zoomDisplay {
            min-width: 60px;
            text-align: center;
            color: #4ade80;
            font-weight: 700;
            font-size: 13px;
            background: rgba(74, 222, 128, 0.08);
            border: 1px solid rgba(74, 222, 128, 0.18);
            border-radius: 8px;
            padding: 6px 10px;
        }

        /* ── Classroom name badge in navbar ── */
        .classroom-badge {
            font-size: 12px;
            font-weight: 600;
            color: #e2e8f0;
            letter-spacing: 0.05em;
            background: rgba(255, 255, 255, 0.06);
            border: 1px solid rgba(255, 255, 255, 0.10);
            border-radius: 8px;
            padding: 5px 12px;
        }

        /* ── Responsive ── */
        @media (max-width: 600px) {

            .navbar,
            .dock {
                padding: 7px 8px;
                gap: 5px;
            }

            button {
                padding: 6px 10px;
                font-size: 12px;
            }

            .main {
                padding: 52px 4px 62px;
            }
        }

        @media (max-width: 400px) {
            button {
                padding: 5px 8px;
                font-size: 11px;
            }
        }
    </style>
</head>

<body>

    <div class="navbar">
        <button class="btn-back" onclick="window.location.href='/dashboard/maintenance/'">← Dashboard</button>
        <span class="classroom-badge">{{ classroom.name }} – {{ classroom.floor.building.name }}</span>
        <button onclick="undo()">Undo</button>
        <button onclick="redo()">Redo</button>
        <button onclick="groupSelected()">Group</button>
        <button onclick="ungroupSelected()">Ungroup</button>
        <button onclick="duplicateSelected()">Duplicate</button>
        <button onclick="deleteSelected()" class="btn-danger">Delete</button>
        <button onclick="rotateLeft()">⟲</button>
        <button onclick="rotateRight()">⟳</button>
        <button onclick="clearCanvas()" class="btn-danger">Clear</button>
        <button onclick="downloadPNG()">PNG</button>
        <button onclick="downloadPDF()">PDF</button>
        <button onclick="zoomIn()">Zoom +</button>
        <button onclick="zoomOut()">Zoom −</button>
        <button onclick="resetZoom()">Reset Zoom</button>
        <button onclick="saveToServer()" class="btn-save">💾 Save</button>
        <span id="zoomDisplay">100%</span>
    </div>

    <div class="main">
        <div class="canvas" id="wrapper">
            <canvas id="classCanvas"></canvas>
        </div>
    </div>

    <div class="dock">
        <button onclick="addFan()">+ Fan</button>
        <button onclick="addLight()">+ Light</button>
        <button onclick="addBoard()">+ Board</button>
        <button onclick="addProjector()">+ Projector</button>
        <button onclick="addClock()">+ Clock</button>
        <button onclick="addSwitch()">+ Switch</button>
        <button onclick="addDoor()">+ Door</button>
        <button onclick="addWindow()">+ Window</button>
        <button onclick="addCustom()">+ Custom</button>
        <span style="width:1px;background:rgba(255,255,255,0.15);margin:0 4px;align-self:stretch;"></span>
        <select id="copyFromSelect"
            style="background:rgba(15,23,42,0.7);border:1px solid rgba(255,255,255,0.18);border-radius:10px;color:#e2e8f0;padding:6px 10px;font-size:12px;font-family:inherit;cursor:pointer;max-width:200px;">
            <option value="">— Copy From Classroom —</option>
            {% for c in all_classrooms %}
            <option value="{{ c.id }}">{{ c.name }} ({{ c.floor.building.name }})</option>
            {% endfor %}
        </select>
        <button onclick="loadPreset()"
            style="background:rgba(99,102,241,0.15);border:1px solid rgba(99,102,241,0.35);color:#a5b4fc;">📋 Load
            Preset</button>
    </div>

    <script>
        // Django variables for backend integration
        const CSRF_TOKEN = '{{ csrf_token }}';
        const SAVE_URL = "{% url 'infrastructure:save_map' classroom.id %}";
        const ASSETS_ENDPOINT = "/map/assets/";  // + classroom_id + /
        const initialAssets = {{ assets_json| safe }};


        const canvas = new fabric.Canvas('classCanvas', {
            preserveObjectStacking: true,
            selection: true,
            allowTouchScrolling: false
        });

        const baseWidth = 794;
        const baseHeight = 1123;

        canvas.backgroundColor = "#ffffff";   // ← restored: white canvas background like original

        /* ---------------- CONTROL STYLE ---------------- */
        fabric.Object.prototype.cornerSize = 10;
        fabric.Object.prototype.touchCornerSize = 20;
        fabric.Object.prototype.cornerStyle = 'circle';
        fabric.Object.prototype.cornerColor = '#4CAF50';
        fabric.Object.prototype.borderColor = '#4CAF50';
        fabric.Object.prototype.transparentCorners = false;

        /* ---------------- FIT + ZOOM SYSTEM ---------------- */
        let fitScale = 1;
        let currentZoom = 1;
        const zoomStep = 0.1;
        const maxZoom = 3;
        const minZoom = 0.2;

        function updateZoomDisplay() {
            document.getElementById("zoomDisplay").innerText = Math.round(currentZoom * 100) + "%";
        }

        function applyZoom(centerPoint = null) {
            const totalScale = fitScale * currentZoom;

            canvas.setDimensions({
                width: baseWidth * totalScale,
                height: baseHeight * totalScale
            });

            if (centerPoint) {
                canvas.zoomToPoint(centerPoint, totalScale);
            } else {
                canvas.setZoom(totalScale);
            }

            canvas.renderAll();
        }

        function fitToScreen() {
            const wrapper = document.getElementById('wrapper');
            if (!wrapper) return;

            const w = wrapper.clientWidth;
            const h = wrapper.clientHeight;

            fitScale = Math.min(w / baseWidth, h / baseHeight);
            fitScale = Math.max(fitScale, 0.35); // prevent too small on narrow screens

            applyZoom();
            updateZoomDisplay();
        }

        function zoomIn() {
            if (currentZoom < maxZoom) {
                currentZoom += zoomStep;
                applyZoom();
                updateZoomDisplay();
            }
        }

        function zoomOut() {
            if (currentZoom > minZoom) {
                currentZoom -= zoomStep;
                applyZoom();
                updateZoomDisplay();
            }
        }

        function resetZoom() {
            currentZoom = 1;
            applyZoom();
            updateZoomDisplay();
        }

        window.addEventListener('resize', fitToScreen);
        setTimeout(() => {
            fitToScreen();
        }, 80);

        /* Prevent pinch zoom */
        const canvasElement = document.getElementById('classCanvas');
        canvasElement.addEventListener('touchstart', e => { if (e.touches.length > 1) e.preventDefault(); }, { passive: false });
        canvasElement.addEventListener('touchmove', e => { if (e.touches.length > 1) e.preventDefault(); }, { passive: false });
        canvasElement.addEventListener('gesturestart', e => e.preventDefault());
        canvasElement.addEventListener('gesturechange', e => e.preventDefault());
        canvasElement.addEventListener('gestureend', e => e.preventDefault());

        /* ---------------- HISTORY ---------------- */
        let history = [];
        let historyIndex = -1;
        let isRestoring = false;

        function saveState() {
            if (isRestoring) return;
            const state = JSON.stringify(canvas.toJSON());
            if (historyIndex >= 0 && history[historyIndex] === state) return;
            history = history.slice(0, historyIndex + 1);
            history.push(state);
            historyIndex++;
        }

        function undo() {
            if (historyIndex > 0) {
                isRestoring = true;
                historyIndex--;
                canvas.loadFromJSON(history[historyIndex], () => {
                    applyZoom();
                    isRestoring = false;
                });
            }
        }

        function redo() {
            if (historyIndex < history.length - 1) {
                isRestoring = true;
                historyIndex++;
                canvas.loadFromJSON(history[historyIndex], () => {
                    applyZoom();
                    isRestoring = false;
                });
            }
        }

        canvas.on({
            'object:added': () => { if (!isRestoring) saveState(); },
            'object:modified': () => { if (!isRestoring) saveState(); },
            'object:removed': () => { if (!isRestoring) saveState(); },
            'object:moving': e => keepInsideCanvas(e.target)
        });

        /* ---------------- BOUNDARY ---------------- */
        function keepInsideCanvas(obj) {
            obj.setCoords();                     // make sure bounding info is fresh
            const bound = obj.getBoundingRect(true);  // true = use transformed (rotated) coords

            // Calculate how much we need to push the object back
            let dx = 0;
            let dy = 0;

            if (bound.left < 0) {
                dx = -bound.left;                // push right
            }
            if (bound.top < 0) {
                dy = -bound.top;                 // push down
            }
            if (bound.left + bound.width > baseWidth) {
                dx = baseWidth - (bound.left + bound.width);   // push left
            }
            if (bound.top + bound.height > baseHeight) {
                dy = baseHeight - (bound.top + bound.height);  // push up
            }

            // Apply the minimal correction (only one direction usually wins per axis)
            if (dx !== 0) obj.left += dx;
            if (dy !== 0) obj.top += dy;

            obj.setCoords();  // important: refresh coords after move
        }
        /* ---------------- OBJECT CREATION ---------------- */
        let offsetCounter = 0;

        function createObject(text, w, h, color) {
            const rect = new fabric.Rect({
                width: w, height: h, fill: color, stroke: 'black', strokeWidth: 2,
                originX: 'center', originY: 'center'
            });

            const label = new fabric.Text(text, {
                fontSize: 16, fontWeight: 'bold',
                originX: 'center', originY: 'center', fill: 'black'
            });

            offsetCounter += 20;

            return new fabric.Group([rect, label], {
                left: 100 + offsetCounter,
                top: 100 + offsetCounter,
                assetType: text.toLowerCase()
            });
        }

        function addFan() { canvas.add(createObject("Fan", 60, 60, "#e3f2fd")); }
        function addLight() { canvas.add(createObject("Light", 80, 30, "#fff9c4")); }
        function addBoard() { canvas.add(createObject("Board", 200, 80, "#c8e6c9")); }
        function addProjector() { canvas.add(createObject("Projector", 120, 50, "#ffe0b2")); }
        function addClock() { canvas.add(createObject("Clock", 70, 70, "#f8bbd0")); }
        function addSwitch() { canvas.add(createObject("Switch", 100, 50, "#d7ccc8")); }
        function addDoor() { canvas.add(createObject("Door", 80, 150, "#bcaaa4")); }
        function addWindow() { canvas.add(createObject("Window", 150, 80, "#b3e5fc")); }

        function addCustom() {
            const name = prompt("Enter object name:");
            if (name) canvas.add(createObject(name, 100, 80, "#e1bee7"));
        }

        /* ---------------- CONTROLS ---------------- */
        function groupSelected() {
            const active = canvas.getActiveObject();
            if (active?.type === 'activeSelection') {
                active.toGroup();
                saveState();
            }
        }

        function ungroupSelected() {
            const active = canvas.getActiveObject();
            if (active?.type === 'group') {
                active.toActiveSelection();
                saveState();
            }
        }

        function duplicateSelected() {
            const active = canvas.getActiveObject();
            if (!active) return;
            active.clone(cloned => {
                cloned.set({ left: active.left + 30, top: active.top + 30 });
                canvas.add(cloned);
                canvas.setActiveObject(cloned);
                saveState();
            });
        }

        function deleteSelected() {
            canvas.getActiveObjects().forEach(obj => canvas.remove(obj));
            canvas.discardActiveObject().renderAll();
            saveState();
        }

        function rotateLeft() {
            const active = canvas.getActiveObject();
            if (active) {
                active.rotate((active.angle - 15) % 360);
                canvas.renderAll();
                saveState();
            }
        }

        function rotateRight() {
            const active = canvas.getActiveObject();
            if (active) {
                active.rotate((active.angle + 15) % 360);
                canvas.renderAll();
                saveState();
            }
        }

        function clearCanvas() {
            if (confirm("Clear Canvas?")) {
                canvas.clear();
                canvas.backgroundColor = "#ffffff";
                saveState();
            }
        }

        /* ---------------- LOAD EXISTING ASSETS FROM BACKEND ---------------- */
        function getColorForType(type) {
            const colors = {
                fan: '#e3f2fd',
                light: '#fff9c4',
                board: '#c8e6c9',
                projector: '#ffe0b2',
                clock: '#f8bbd0',
                switch: '#d7ccc8',
                door: '#bcaaa4',
                window: '#b3e5fc',
                ac: '#d1f2eb',
                default: '#e1bee7'
            };
            const key = (type || 'default').toLowerCase();
            return colors[key] || colors.default;
        }

        function loadInitialAssets() {
            if (!Array.isArray(initialAssets)) return;

            initialAssets.forEach(asset => {
                const rect = new fabric.Rect({
                    width: asset.width,
                    height: asset.height,
                    fill: getColorForType(asset.asset_type),
                    stroke: 'black',
                    strokeWidth: 2,
                    originX: 'center',
                    originY: 'center'
                });

                const labelText = (asset.asset_type || 'Asset');
                const label = new fabric.Text(labelText.charAt(0).toUpperCase() + labelText.slice(1), {
                    fontSize: 16,
                    fontWeight: 'bold',
                    originX: 'center',
                    originY: 'center',
                    fill: 'black'
                });

                const group = new fabric.Group([rect, label], {
                    left: asset.position_x,
                    top: asset.position_y,
                    angle: asset.rotation || 0,
                    assetType: asset.asset_type || 'custom'
                });

                canvas.add(group);
            });

            canvas.renderAll();
            saveState();
        }

        /* ---------------- EXPORT ---------------- */
        function downloadPNG() {
            const dataURL = canvas.toDataURL({ format: 'png', multiplier: 2, quality: 1 });
            const link = document.createElement('a');
            link.href = dataURL;
            link.download = "classmap.png";
            link.click();
        }

        function downloadPDF() {
            const dataURL = canvas.toDataURL({ format: 'png', multiplier: 2, quality: 1 });
            const pdf = new jspdf.jsPDF({ orientation: "portrait", unit: "px", format: [baseWidth, baseHeight] });
            pdf.addImage(dataURL, 'PNG', 0, 0, baseWidth, baseHeight);
            pdf.save("classmap.pdf");
        }

        saveState();

        /* ---------------- SAVE TO BACKEND ---------------- */
        function saveToServer() {
            const payloadAssets = [];

            canvas.getObjects().forEach(obj => {
                if (obj.type === 'group') {
                    const rect = obj.getObjects('rect')[0];
                    if (!rect) return;

                    const assetType =
                        obj.assetType ||
                        (obj._objects && obj._objects[1] && obj._objects[1].text.toLowerCase()) ||
                        'custom';

                    payloadAssets.push({
                        asset_type: assetType,
                        position_x: Math.round(obj.left * 100) / 100,
                        position_y: Math.round(obj.top * 100) / 100,
                        width: Math.round(rect.width * 100) / 100,
                        height: Math.round(rect.height * 100) / 100,
                        rotation: Math.round((obj.angle || 0) * 100) / 100
                    });
                }
            });

            fetch(SAVE_URL, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': CSRF_TOKEN
                },
                body: JSON.stringify({ assets: payloadAssets })
            })
                .then(response => response.json())
                .then(data => {
                    if (data.success) {
                        alert('Map saved successfully!');
                    } else {
                        alert('Save failed: ' + (data.error || 'Unknown error'));
                    }
                })
                .catch(err => {
                    console.error(err);
                    alert('Could not save – check console for details.');
                });
        }

        // ── Copy From Preset ──────────────────────────────────────────────
        function loadPreset() {
            const sel = document.getElementById('copyFromSelect');
            const srcId = sel.value;
            if (!srcId) { alert('Please select a classroom to copy from.'); return; }

            fetch(ASSETS_ENDPOINT + srcId + '/', {
                headers: { 'X-CSRFToken': CSRF_TOKEN }
            })
                .then(r => r.json())
                .then(data => {
                    if (data.error) { alert('Error: ' + data.error); return; }
                    const assets = data.assets || [];
                    if (assets.length === 0) { alert('That classroom has no saved assets.'); return; }

                    assets.forEach(a => {
                        const fill = getColorForType(a.asset_type);
                        const labelText = (a.asset_type || 'asset');
                        const rect = new fabric.Rect({
                            width: a.width || 80, height: a.height || 60,
                            fill: fill, stroke: 'black', strokeWidth: 2,
                            originX: 'center', originY: 'center'
                        });
                        const label = new fabric.Text(
                            labelText.charAt(0).toUpperCase() + labelText.slice(1),
                            { fontSize: 16, fontWeight: 'bold', originX: 'center', originY: 'center', fill: 'black' }
                        );
                        const group = new fabric.Group([rect, label], {
                            left: (a.position_x || 50) + Math.random() * 30,
                            top:  (a.position_y || 50) + Math.random() * 30,
                            angle: a.rotation || 0,
                            assetType: a.asset_type || 'custom'
                        });
                        canvas.add(group);
                    });
                    canvas.renderAll();
                    saveState();

                    // Toast notification
                    const toast = document.createElement('div');
                    toast.textContent = `✅ Loaded ${assets.length} asset(s) from "${data.classroom_name}". Press 💾 Save to keep.`;
                    Object.assign(toast.style, {
                        position: 'fixed', bottom: '80px', left: '50%', transform: 'translateX(-50%)',
                        background: 'rgba(15,23,42,0.95)', border: '1px solid rgba(99,102,241,0.4)',
                        color: '#a5b4fc', padding: '10px 22px', borderRadius: '12px', fontSize: '13px',
                        fontWeight: '600', zIndex: '9999', boxShadow: '0 8px 32px rgba(0,0,0,0.5)',
                        transition: 'opacity 0.5s',
                    });
                    document.body.appendChild(toast);
                    setTimeout(() => { toast.style.opacity = '0'; setTimeout(() => toast.remove(), 500); }, 3500);
                })
                .catch(err => { console.error(err); alert('Could not load preset. Check console.'); });
        }

        // After initial fit, also load assets from backend
        setTimeout(() => {
            fitToScreen();
            loadInitialAssets();
        }, 120);
    </script>
</body>

</html>
```

---

### File: `login_backend/dashboard/templates/student_dashboard.html`

```html
{% extends 'base_dashboard.html' %}

{% block title %}Student Dashboard – {{ user.username }}{% endblock %}

{% block extra_head %}
<style>
    .card {
        max-width: 900px !important;
    }

    /* ── Stat strip ── */
    .stat-strip {
        display: flex;
        flex-wrap: wrap;
        gap: 12px;
        margin-bottom: 24px;
    }

    .stat-box {
        flex: 1;
        min-width: 120px;
        background: rgba(255, 255, 255, 0.04);
        border: 1px solid rgba(255, 255, 255, 0.08);
        border-radius: 14px;
        padding: 16px 18px;
        text-align: center;
        transition: border-color 0.2s;
    }

    .stat-box:hover {
        border-color: rgba(255, 255, 255, 0.15);
    }

    .stat-box .num {
        font-size: 28px;
        font-weight: 700;
        color: #f1f5f9;
        line-height: 1;
    }

    .stat-box .lbl {
        font-size: 11px;
        color: #b0bec5;
        text-transform: uppercase;
        letter-spacing: 0.06em;
        margin-top: 4px;
    }

    .stat-box .num.blue {
        color: #60a5fa;
    }

    .stat-box .num.green {
        color: #4ade80;
    }

    .stat-box .num.purple {
        color: #a5b4fc;
    }

    /* ── Action cards ── */
    .action-section {
        margin-bottom: 20px;
    }

    .action-title {
        font-size: 11px;
        font-weight: 700;
        color: #c9d1d9;
        text-transform: uppercase;
        letter-spacing: 0.08em;
        margin-bottom: 14px;
        padding-bottom: 10px;
        border-bottom: 1px solid rgba(255, 255, 255, 0.07);
    }

    .action-btns {
        display: flex;
        flex-wrap: wrap;
        gap: 10px;
    }

    .action-btn {
        display: inline-flex;
        align-items: center;
        gap: 8px;
        border-radius: 12px;
        padding: 11px 20px;
        font-size: 13px;
        font-weight: 600;
        cursor: pointer;
        text-decoration: none;
        transition: all 0.2s ease;
        border: none;
        font-family: inherit;
        white-space: nowrap;
    }

    .action-btn.primary {
        background: #ffffff;
        color: #0f172a;
    }

    .action-btn.primary:hover {
        background: #f1f5f9;
        box-shadow: 0 0 22px rgba(255, 255, 255, 0.20);
        transform: scale(1.02);
    }

    .action-btn.glass {
        background: rgba(255, 255, 255, 0.07);
        color: #e2e8f0;
        border: 1px solid rgba(255, 255, 255, 0.12);
    }

    .action-btn.glass:hover {
        background: rgba(255, 255, 255, 0.13);
        color: #ffffff;
        box-shadow: 0 4px 16px rgba(0, 0, 0, 0.3);
        transform: translateY(-1px);
    }

    .action-btn.blue {
        background: rgba(59, 130, 246, 0.12);
        color: #93c5fd;
        border: 1px solid rgba(59, 130, 246, 0.22);
    }

    .action-btn.blue:hover {
        background: rgba(59, 130, 246, 0.24);
        color: #bfdbfe;
        border-color: rgba(59, 130, 246, 0.40);
        box-shadow: 0 4px 16px rgba(59, 130, 246, 0.20);
    }

    .tip-text {
        font-size: 12px;
        color: #aab4c0;
        margin-bottom: 16px;
        line-height: 1.6;
    }

    .email-verify-banner {
        background: rgba(251, 191, 36, 0.08);
        border: 1px solid rgba(251, 191, 36, 0.20);
        border-radius: 12px;
        padding: 12px 16px;
        font-size: 13px;
        color: #fbbf24;
        margin-bottom: 20px;
        display: flex;
        align-items: center;
        gap: 10px;
    }
</style>
{% endblock %}

{% block profile_details %}{% endblock %}

{% block extra_content %}

{% if not user.is_email_verified %}
<div class="email-verify-banner">
    ⚠️ Your email is not verified. Please verify to access all features.
</div>
{% endif %}

{# ── Stat Strip ── #}
<div class="stat-strip">
    <div class="stat-box">
        <div class="num blue">{{ total_reports }}</div>
        <div class="lbl">Total Reports</div>
    </div>
    <div class="stat-box">
        <div class="num green">{{ open_reports }}</div>
        <div class="lbl">In Progress</div>
    </div>
    <div class="stat-box">
        <div class="num purple">{{ resolved_reports }}</div>
        <div class="lbl">Resolved</div>
    </div>
</div>

{# ── My Class Info ── #}
{% if class_section %}
<div
    style="background:rgba(99,102,241,0.08);border:1px solid rgba(99,102,241,0.20);border-radius:14px;padding:18px 20px;margin-bottom:22px;">
    <div
        style="font-size:11px;text-transform:uppercase;letter-spacing:.07em;font-weight:700;color:#6366f1;margin-bottom:10px;">
        🎓 My Class</div>
    <div style="display:flex;flex-wrap:wrap;gap:10px;align-items:center;">
        <span
            style="background:rgba(99,102,241,0.15);border:1px solid rgba(99,102,241,0.28);border-radius:10px;padding:5px 14px;font-size:13px;font-weight:700;color:#a5b4fc;">{{ class_section.class_no }}</span>
        {% if section_cr %}
        <span style="font-size:12px;color:#c9d1d9;">CR1: <strong style="color:#e2e8f0;">{{ section_cr.full_name|default:section_cr.username }}</strong> <span style="color:#aab4c0;">({{ section_cr.username }})</span></span>
        {% endif %}
        {% if section_cr2 %}
        <span style="font-size:12px;color:#c9d1d9;">CR2: <strong style="color:#e2e8f0;">{{ section_cr2.full_name|default:section_cr2.username }}</strong> <span style="color:#aab4c0;">({{ section_cr2.username }})</span></span>
        {% endif %}
        {% if section_classroom %}
        <a href="{% url 'reports:classroom_map' section_classroom.id %}"
            style="background:rgba(74,222,128,0.10);border:1px solid rgba(74,222,128,0.22);border-radius:10px;padding:5px 14px;font-size:12px;color:#4ade80;font-weight:600;text-decoration:none;transition:background .2s;"
            onmouseover="this.style.background='rgba(74,222,128,0.20)'"
            onmouseout="this.style.background='rgba(74,222,128,0.10)'">
            🚪 View Our Classroom ({{ section_classroom.name }})
        </a>
        {% endif %}
    </div>
</div>
{% endif %}

{# ── Section: Report a Fault ── #}
<div class="action-section">
    <div class="action-title">📋 Report a Classroom Issue</div>
    <p class="tip-text">
        Browse classrooms, open the 2D asset map, and click any faulty asset to submit a report.
        Or choose "Other" to report a general classroom issue.
    </p>
    <div class="action-btns">
        <a href="{% url 'reports:select_classroom' %}" class="action-btn primary">
            🗺️ Open Classroom Map
        </a>
        <a href="{% url 'reports:my_reports' %}" class="action-btn glass">
            📄 My Reports &amp; Status
        </a>
    </div>
</div>

{# ── Section: About Reports ── #}
<div class="action-section" style="margin-top: 24px;">
    <div class="action-title">ℹ️ How Reporting Works</div>
    <div style="display: flex; flex-direction: column; gap: 8px; font-size: 13px; color: #b0bec5; line-height: 1.6;">
        <span>1️⃣ Select a classroom and click a faulty asset on the map.</span>
        <span>2️⃣ Describe the issue, choose severity, and optionally add a photo.</span>
        <span>3️⃣ Your report goes to the Class Representative for review.</span>
        <span>4️⃣ If approved, the Maintenance Admin handles it and marks it resolved.</span>
    </div>
</div>

{% endblock %}
```

---

### File: `login_backend/accounts/models.py`

```python
from django.contrib.auth.models import AbstractUser, BaseUserManager
from django.db import models
from django.core.exceptions import ValidationError
from django.utils.translation import gettext_lazy as _
from django.utils import timezone


class UserRole(models.TextChoices):
    STUDENT     = "student",     "Student"
    CR          = "cr",          "Class Representative"
    MAINTENANCE = "maintenance", "Maintenance Admin"
    SUPERADMIN  = "superadmin",  "Super Admin"


class CustomUserManager(BaseUserManager):
    """
    Custom manager to auto-generate username from email prefix during creation.
    """
    def _create_user(self, email, password, **extra_fields):
        if not email:
            raise ValueError("The Email field must be set")

        email = self.normalize_email(email)
        username = email.split('@')[0].strip().lower()

        user = self.model(email=email, username=username, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_user(self, email, password=None, **extra_fields):
        extra_fields.setdefault('is_staff', False)
        extra_fields.setdefault('is_superuser', False)
        return self._create_user(email, password, **extra_fields)

    def create_superuser(self, email, password=None, **extra_fields):
        extra_fields.setdefault('is_staff', True)
        extra_fields.setdefault('is_superuser', True)

        if extra_fields.get('is_staff') is not True:
            raise ValueError('Superuser must have is_staff=True.')
        if extra_fields.get('is_superuser') is not True:
            raise ValueError('Superuser must have is_superuser=True.')

        return self._create_user(email, password, **extra_fields)


class CustomUser(AbstractUser):
    """
    Custom user model where username (registration number) is the primary key.
    No separate numeric id field.
    """
    username = models.CharField(
        max_length=150,
        primary_key=True,
        verbose_name='Registration Number',
        help_text='Auto-derived from email prefix (e.g. adr34re345)',
    )

    email = models.EmailField(
        _('email address'),
        unique=True,
        error_messages={'unique': _('A user with that email already exists.')},
    )

    role = models.CharField(
        max_length=20,
        choices=UserRole.choices,
        default=UserRole.STUDENT,
        help_text="User's role determines permissions and dashboard access.",
    )

    is_email_verified = models.BooleanField(
        default=False,
        help_text="True after successful OTP verification.",
    )

    class_section = models.ForeignKey(
        'ClassSection',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='students',
        verbose_name='Class/Section',
    )

    assigned_block = models.CharField(
        max_length=100,
        blank=True,
        verbose_name='Assigned Block/Area',
        help_text='For Maintenance Admins: e.g. "Block A", "Lab Wing". Used for report routing.',
    )

    full_name = models.CharField(max_length=150, blank=True)
    department = models.CharField(max_length=100, blank=True)

    profile_picture = models.ImageField(
        upload_to='profile_pictures/%Y/%m/%d/',
        null=True,
        blank=True,
        verbose_name='Profile Picture',
        help_text='Optional profile picture (shown in dashboard if uploaded)',
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    USERNAME_FIELD = 'email'
    REQUIRED_FIELDS = []

    objects = CustomUserManager()

    class Meta:
        verbose_name = 'User'
        verbose_name_plural = 'Users'
        ordering = ['username']
        indexes = [
            models.Index(fields=['role']),
            models.Index(fields=['email']),
        ]

    def clean(self):
        super().clean()
        if self.email and not self.email.lower().endswith('@cea.ac.in'):
            raise ValidationError(_("Only @cea.ac.in email addresses are allowed."))

    def save(self, *args, **kwargs):
        # Fallback only (manager usually handles username)
        if not self.username and self.email:
            self.username = self.email.split('@')[0].strip().lower()
        self.full_clean()
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.username} ({self.email}) ({self.get_role_display()})"

    @property
    def is_cr(self):
        return self.role == UserRole.CR

    @property
    def is_maintenance_admin(self):
        return self.role == UserRole.MAINTENANCE

    @property
    def is_super_admin(self):
        return self.role == UserRole.SUPERADMIN or self.is_superuser

    @property
    def registration_number(self):
        return self.username

    @property
    def is_cr1(self):
        """True if this user is the primary CR of their ClassSection."""
        try:
            return bool(self.managed_class)
        except Exception:
            return False

    @property
    def is_cr2(self):
        """True if this user is the secondary CR of their ClassSection."""
        try:
            return bool(self.managed_class_secondary)
        except Exception:
            return False

    @property
    def managed_section(self):
        """Returns the ClassSection this CR manages (CR1 or CR2 slot)."""
        try:
            return self.managed_class
        except Exception:
            pass
        try:
            return self.managed_class_secondary
        except Exception:
            return None


class ClassSection(models.Model):
    class_no = models.CharField(
        max_length=50,
        unique=True,
        verbose_name='Class/Section Number',
    )

    cr = models.OneToOneField(
        CustomUser,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='managed_class',
        limit_choices_to={'role': UserRole.CR},
        verbose_name='CR 1 (Primary)',
    )

    cr2 = models.OneToOneField(
        CustomUser,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='managed_class_secondary',
        limit_choices_to={'role': UserRole.CR},
        verbose_name='CR 2 (Secondary)',
    )

    # The classroom this section is "assigned to" for reporting purposes.
    # CR can only moderate reports from this classroom.
    # Students see a "My Classroom" quick-link on their dashboard.
    assigned_classroom = models.OneToOneField(
        'infrastructure.Classroom',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='assigned_section',
        verbose_name='Assigned Classroom',
        help_text='Students in this section submit reports for this classroom. CR moderates only its reports.',
    )

    created_by = models.ForeignKey(
        'CustomUser',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='created_sections',
        verbose_name='Created By',
        help_text='Maintenance admin who created this section.',
    )

    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'Class Section'
        verbose_name_plural = 'Class Sections'
        ordering = ['class_no']

    def __str__(self):
        return self.class_no

    @property
    def is_empty_placeholder(self):
        return self.class_no.lower() == 'empty'

    def get_cr_names(self):
        """Returns a display string like 'Alice (CR1), Bob (CR2)' or 'Not assigned'."""
        parts = []
        if self.cr:
            parts.append(f"{self.cr.full_name or self.cr.username} (CR1)")
        if self.cr2:
            parts.append(f"{self.cr2.full_name or self.cr2.username} (CR2)")
        return ', '.join(parts) if parts else 'No CR assigned'


class AdminSecretCode(models.Model):
    code = models.CharField(max_length=100, unique=True)
    is_used = models.BooleanField(default=False)
    used_by = models.ForeignKey(
        CustomUser,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='used_secret_codes',
    )
    used_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'Admin Secret Code'
        verbose_name_plural = 'Admin Secret Codes'

    def __str__(self):
        status = "used" if self.is_used else "available"
        return f"{self.code} ({status})"

    def mark_used(self, user):
        if not self.is_used:
            self.is_used = True
            self.used_by = user
            self.used_at = timezone.now()
            self.save()
```

---

### File: `login_backend/accounts/__init__.py`

```python

```

---

### File: `login_backend/accounts/apps.py`

```python
from django.apps import AppConfig


class AccountsConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'accounts'

```

---

### File: `login_backend/accounts/forms.py`

```python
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
```

---

### File: `login_backend/accounts/admin.py`

```python
# accounts/admin.py
from django.contrib import admin
from django.utils.html import format_html
from .models import CustomUser, ClassSection, AdminSecretCode


@admin.register(CustomUser)
class CustomUserAdmin(admin.ModelAdmin):
    list_display = ('username', 'full_name', 'email', 'role', 'class_section', 'department', 'is_email_verified', 'date_joined')
    list_filter  = ('role', 'department', 'is_email_verified')
    search_fields = ('username', 'email', 'full_name')
    ordering = ('role', 'username')
    list_select_related = ('class_section',)


@admin.register(ClassSection)
class ClassSectionAdmin(admin.ModelAdmin):
    list_display  = ('class_no', 'get_cr1', 'get_cr2', 'assigned_classroom', 'student_count', 'is_active', 'created_at')
    list_filter   = ('is_active',)
    search_fields = ('class_no', 'cr__username', 'cr2__username', 'assigned_classroom__name')
    list_select_related = ('cr', 'cr2', 'assigned_classroom', 'assigned_classroom__floor', 'assigned_classroom__floor__building')
    raw_id_fields = ('cr', 'cr2', 'assigned_classroom')

    @admin.display(description='CR 1')
    def get_cr1(self, obj):
        if obj.cr:
            return format_html('<span style="color:#4ade80;font-weight:600">{}</span>', obj.cr.username)
        return format_html('<span style="color:#475569">—</span>')

    @admin.display(description='CR 2')
    def get_cr2(self, obj):
        if obj.cr2:
            return format_html('<span style="color:#93c5fd;font-weight:600">{}</span>', obj.cr2.username)
        return format_html('<span style="color:#475569">—</span>')

    @admin.display(description='Students')
    def student_count(self, obj):
        return obj.students.count()


@admin.register(AdminSecretCode)
class AdminSecretCodeAdmin(admin.ModelAdmin):
    list_display  = ('code', 'is_used', 'used_by', 'used_at', 'created_at')
    list_filter   = ('is_used',)
    search_fields = ('code', 'used_by__username')
    readonly_fields = ('used_by', 'used_at')
```

---

### File: `login_backend/accounts/tests.py`

```python
from django.test import TestCase

# Create your tests here.

```

---

### File: `login_backend/accounts/urls.py`

```python
# accounts/urls.py (update or add)
from django.urls import path
from .views import (
    SignupView,
    check_email,
    login_view,
    dashboard_view,
    logout_view,
)

app_name = 'accounts'

urlpatterns = [
    path('signup/', SignupView.as_view(), name='signup'),
    path('check-email/', check_email, name='check_email'),
    path('login/', login_view, name='login'),
    path('dashboard/', dashboard_view, name='dashboard'),
    path('logout/', logout_view, name='logout'),
]
```

---

### File: `login_backend/accounts/views.py`

```python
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
```

---

### File: `login_backend/accounts/static/style.css`

```css
/* ═══════════════════════════════════════════
   GLOBAL RESET
═══════════════════════════════════════════ */
* {
    margin: 0;
    padding: 0;
    box-sizing: border-box;
    font-family: 'Inter', 'Segoe UI', Roboto, sans-serif;
}

/* ═══════════════════════════════════════════
   BODY
═══════════════════════════════════════════ */
body {
    background-color: #233d4c;
    min-height: 100vh;
    position: relative;
    color: #ffffff;
}

/* ── Background Blobs (all pages) ── */
body::before,
body::after {
    content: '';
    position: fixed;
    width: 500px;
    height: 500px;
    border-radius: 50%;
    filter: blur(100px);
    z-index: 0;
    opacity: 0.45;
    pointer-events: none;
}

body::before {
    top: -10%;
    left: -5%;
    background: radial-gradient(circle, #3b82f6 0%, transparent 70%);
}

body::after {
    bottom: -10%;
    right: -5%;
    background: radial-gradient(circle, #6366f1 0%, transparent 70%);
}

/* ═══════════════════════════════════════════
   NAV
═══════════════════════════════════════════ */
nav {
    position: sticky;
    top: 0;
    left: 0;
    width: 100%;
    z-index: 100;
    background: rgba(255, 255, 255, 0.06);
    backdrop-filter: blur(20px);
    -webkit-backdrop-filter: blur(20px);
    border-bottom: 1px solid rgba(255, 255, 255, 0.1);
    padding: 0 28px;
    display: flex;
    justify-content: space-between;
    align-items: center;
}

nav ul {
    list-style: none;
    display: flex;
    gap: 8px;
    padding: 12px 0;
    margin: 0;
    align-items: center;
}

nav ul li {
    list-style: none;
}

nav ul li a {
    text-decoration: none;
    font-size: 12px;
    font-weight: 600;
    color: #c9d1d9;
    padding: 7px 16px;
    border-radius: 10px;
    transition: all 0.2s ease;
    letter-spacing: 0.06em;
    display: inline-block;
}

nav ul li a:hover,
nav ul li a.active {
    color: #ffffff;
    background: rgba(255, 255, 255, 0.12);
}

nav ul li a.logout:hover {
    color: #f87171;
    background: rgba(248, 113, 113, 0.12);
}

nav li h3.username {
    margin: 0;
    font-size: 13px;
    font-weight: 600;
    color: #e2e8f0;
}

#nav-right {
    display: flex;
    gap: 12px;
    align-items: center;
}

/* ═══════════════════════════════════════════
   CONTAINER
   — login/signup: centres card vertically
   — dashboard:    flows from top
═══════════════════════════════════════════ */
.container {
    display: flex;
    justify-content: center;
    align-items: flex-start;
    padding: 40px 20px 60px;
    position: relative;
    z-index: 1;
    /* login/signup need vertical centering via min-height */
    min-height: calc(100vh - 50px);
    align-items: center;
}

/* ═══════════════════════════════════════════
   CARD — frosted glass, all pages
═══════════════════════════════════════════ */
.card {
    background: rgba(255, 255, 255, 0.08);
    backdrop-filter: blur(30px) saturate(180%);
    -webkit-backdrop-filter: blur(30px) saturate(180%);
    border-radius: 28px;
    border: 1px solid rgba(255, 255, 255, 0.15);
    box-shadow:
        0 25px 50px -12px rgba(0, 0, 0, 0.8),
        inset 0 0 15px rgba(255, 255, 255, 0.05);
    width: 100%;
    max-width: 480px;       /* login/signup width */
    padding: 40px;
    box-sizing: border-box;
}

/* dashboard card is wider */
.dashboard-header ~ * ,
.dashboard-header {
    max-width: 100%;
}

.card:has(.dashboard-header) {
    max-width: 900px;
}

.card h2 {
    font-size: 20px;
    font-weight: 700;
    color: #f1f5f9;
    margin-bottom: 28px;
    text-align: center;
}

/* ═══════════════════════════════════════════
   INPUT GROUP — login / signup
═══════════════════════════════════════════ */
.input-group {
    margin-bottom: 20px;
}

.input-group label {
    display: block;
    font-size: 14px;
    font-weight: 500;
    color: #e2e8f0;
    margin-bottom: 10px;
}

.input-group input[type="text"],
.input-group input[type="email"],
.input-group input[type="password"] {
    width: 100%;
    padding: 13px 16px;
    background: rgba(255, 255, 255, 0.06);
    border: 1px solid rgba(255, 255, 255, 0.12);
    border-radius: 12px;
    font-size: 15px;
    color: #ffffff;
    outline: none;
    transition: all 0.3s ease;
}

.input-group input[type="text"]::placeholder,
.input-group input[type="email"]::placeholder,
.input-group input[type="password"]::placeholder {
    color: #b0bec5;
}

.input-group input[type="text"]:focus,
.input-group input[type="email"]:focus,
.input-group input[type="password"]:focus {
    background: rgba(255, 255, 255, 0.12);
    border-color: rgba(255, 255, 255, 0.4);
    box-shadow: 0 0 0 4px rgba(255, 255, 255, 0.05);
}

/* ═══════════════════════════════════════════
   HTMX VALIDATION FEEDBACK
═══════════════════════════════════════════ */
.phone_conflict,
.email_conflict,
.userid_conflict,
.password_conflict {
    min-height: 0;
    font-size: 12px;
    line-height: 1.4;
}

.phone_conflict:not(:empty),
.email_conflict:not(:empty),
.userid_conflict:not(:empty),
.password_conflict:not(:empty) {
    margin-top: 6px;
}

.phone_conflict .error,
.email_conflict .error,
.userid_conflict .error,
.password_conflict .error { color: #f87171; }

.phone_conflict .success,
.email_conflict .success,
.userid_conflict .success { color: #4ade80; }

/* ═══════════════════════════════════════════
   PROFILE PICTURE UPLOAD — signup
═══════════════════════════════════════════ */
.profile-upload {
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 12px;
    background: rgba(255, 255, 255, 0.04);
    border: 1px dashed rgba(255, 255, 255, 0.2);
    border-radius: 16px;
    padding: 24px 20px;
    text-align: center;
}

.profile-upload label:first-of-type {
    font-size: 14px;
    font-weight: 500;
    color: #e2e8f0;
    margin-bottom: 0;
}

.profile-upload .avatar-preview {
    width: 96px;
    height: 96px;
    border-radius: 50%;
    overflow: hidden;
    border: 2px solid rgba(255, 255, 255, 0.2);
    box-shadow: 0 0 20px rgba(0, 0, 0, 0.4);
    cursor: pointer;
    transition: border-color 0.2s ease, box-shadow 0.2s ease;
    background: rgba(255, 255, 255, 0.06);
    flex-shrink: 0;
    display: flex;
    align-items: center;
    justify-content: center;
    margin-bottom: 0;
}

.profile-upload .avatar-preview:hover {
    border-color: rgba(255, 255, 255, 0.5);
    box-shadow: 0 0 28px rgba(255, 255, 255, 0.15);
}

.profile-upload .avatar-preview img {
    width: 100%;
    height: 100%;
    object-fit: cover;
    display: block;
}

#select-upload,
#removebtn {
    padding: 9px 22px;
    border-radius: 10px;
    font-size: 13px;
    font-weight: 600;
    cursor: pointer;
    transition: all 0.2s ease;
    border: none;
}

#select-upload {
    background: rgba(255, 255, 255, 0.12);
    color: #ffffff;
    border: 1px solid rgba(255, 255, 255, 0.2);
}

#select-upload:hover { background: rgba(255, 255, 255, 0.2); }

#removebtn {
    background: rgba(248, 113, 113, 0.15);
    color: #f87171;
    border: 1px solid rgba(248, 113, 113, 0.3);
}

#removebtn:hover { background: rgba(248, 113, 113, 0.28); }

/* ═══════════════════════════════════════════
   SUBMIT BUTTON — login / signup
═══════════════════════════════════════════ */
.card form > button[type="submit"] {
    width: 100%;
    background-color: #ffffff;
    color: #000000;
    padding: 15px 20px;
    border: none;
    border-radius: 14px;
    font-weight: 700;
    font-size: 15px;
    cursor: pointer;
    display: block;
    text-align: center;
    transition: all 0.2s ease;
    margin-top: 24px;
    margin-bottom: 18px;
}

.card form > button[type="submit"]:hover {
    background-color: #f1f5f9;
    transform: scale(1.01);
    box-shadow: 0 0 24px rgba(255, 255, 255, 0.25);
}

.card form > a {
    display: block;
    text-align: center;
    text-decoration: none;
    font-size: 13px;
    color: #c9d1d9;
    transition: color 0.2s;
}

.card form > a:hover { color: #ffffff; }

/* ═══════════════════════════════════════════
   DASHBOARD — header, avatar, details
═══════════════════════════════════════════ */
.dashboard-header {
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: 32px;
    padding-bottom: 24px;
    border-bottom: 1px solid rgba(255, 255, 255, 0.1);
}

.dashboard-greeting {
    font-size: 1.8em;
    font-weight: 700;
    color: #f1f5f9;
}

.dashboard-username {
    color: #c9d1d9;
    font-size: 1.1em;
    margin-top: 6px;
}

/* dashboard avatar — standalone (not inside .profile-upload) */
.dashboard-header .avatar-preview {
    width: 120px;
    height: 120px;
    border-radius: 50%;
    overflow: hidden;
    border: 3px solid rgba(255, 255, 255, 0.25);
    box-shadow:
        0 0 0 4px rgba(255, 255, 255, 0.06),
        0 8px 32px rgba(0, 0, 0, 0.5);
    flex-shrink: 0;
    display: inline-block;
}

.dashboard-header .avatar-preview img {
    width: 100%;
    height: 100%;
    object-fit: cover;
    display: block;
}

.dashboard-details h1 {
    font-size: 13px;
    font-weight: 700;
    color: #c9d1d9;
    text-transform: uppercase;
    letter-spacing: 0.06em;
    margin-bottom: 16px;
    padding-bottom: 10px;
    border-bottom: 1px solid rgba(255, 255, 255, 0.08);
    text-decoration: none;
}

.dashboard-details h2 {
    font-size: 15px;
    font-weight: 600;
    color: #e2e8f0;
    margin-bottom: 10px;
    padding: 14px 18px;
    background: rgba(255, 255, 255, 0.05);
    border-radius: 12px;
    border: 1px solid rgba(255, 255, 255, 0.08);
}

.dashboard-details h3 {
    font-size: 14px;
    font-weight: 500;
    color: #e2e8f0;
    margin-bottom: 10px;
    padding: 12px 18px;
    background: rgba(255, 255, 255, 0.03);
    border-radius: 10px;
    border: 1px solid rgba(255, 255, 255, 0.06);
}

/* ═══════════════════════════════════════════
   MODAL — all pages
═══════════════════════════════════════════ */
.modal-overlay {
    position: fixed;
    top: 0;
    left: 0;
    width: 100%;
    height: 100%;
    background: rgba(0, 0, 0, 0.55);
    backdrop-filter: blur(6px);
    -webkit-backdrop-filter: blur(6px);
    display: none;
    justify-content: center;
    align-items: center;
    z-index: 2000;
    opacity: 0;
    transition: opacity 0.3s ease;
}

.modal-overlay.show {
    display: flex;
    opacity: 1;
}

.modal-box {
    background: rgba(255, 255, 255, 0.09);
    backdrop-filter: blur(30px) saturate(180%);
    -webkit-backdrop-filter: blur(30px) saturate(180%);
    border: 1px solid rgba(255, 255, 255, 0.15);
    box-shadow:
        0 25px 50px -12px rgba(0, 0, 0, 0.8),
        inset 0 0 15px rgba(255, 255, 255, 0.05);
    padding: 36px 40px;
    border-radius: 24px;
    max-width: 400px;
    width: 90%;
    text-align: center;
    transform: scale(0.7);
    transition: transform 0.3s ease;
}

.modal-overlay.show .modal-box {
    transform: scale(1);
}

.modal-message {
    font-size: 16px;
    color: #e2e8f0;
    margin-bottom: 28px;
    line-height: 1.6;
}

.modal-close-btn {
    padding: 12px 32px;
    background-color: #ffffff;
    color: #000000;
    border: none;
    border-radius: 25px;
    cursor: pointer;
    font-size: 15px;
    font-weight: 700;
    transition: all 0.2s ease;
    display: inline-block;
}

.modal-close-btn:hover {
    background-color: #f1f5f9;
    box-shadow: 0 0 20px rgba(255, 255, 255, 0.2);
    transform: scale(1.02);
}
```

---

### File: `login_backend/accounts/templates/login.html`

```html
{% load static %}
<!DOCTYPE html>
<html>
<head>
    <title>LOGIN</title>
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <link rel="stylesheet" href="{% static 'style.css' %}">
</head>
<body>
    <nav>
        <ul>
            <li><a class="active" href="{% url 'accounts:login' %}">LOGIN</a></li>
            <li><a href="{% url 'accounts:signup' %}">SIGN UP</a></li>
        </ul>
    </nav>
    <br>
    <div class="container">
        <div class="card" id="form-card">
            <h2>Login</h2>

            <form method="POST" action="{% url 'accounts:login' %}" enctype="multipart/form-data">
                
                {% csrf_token %}

                <div class="input-group">
                    <label for="userid">User-ID / Email</label>
                    <input type="text" id="userid" name="username" placeholder="Enter your user-id / email" required>
                </div>

                <div class="input-group">
                    <label for="password">Password</label>
                    <input type="password" id="password" name="password" placeholder="Enter your password" required>
                </div>

                <!-- Loading indicator (shows during submit) -->
                <div class="loading-spinner hidden">Logging in...</div>

                <button type="submit">Login</button>
                <a href="{% url 'accounts:signup' %}">new user</a>
            </form>
        </div>
    </div>

    <!-- Your modal remains 100% unchanged -->
    <div id="messageModal" class="modal-overlay">
        <div class="modal-box">
            <div id="modalMessage" class="modal-message"></div>
            <button class="modal-close-btn" onclick="closeModal()">Close</button>
        </div>
    </div>

    <!-- pop up script (unchanged) -->
    <script>
        function showModal(msg) {
            const modal = document.getElementById('messageModal');
            const msgContainer = document.getElementById('modalMessage');
            msgContainer.innerHTML = msg;
            modal.style.display = 'flex';
            setTimeout(() => { modal.classList.add('show'); }, 10);
        }
        function closeModal() {
            const modal = document.getElementById('messageModal');
            modal.classList.remove('show');
            setTimeout(() => { modal.style.display = 'none'; }, 300);
        }
        window.onclick = function(event) {
            const modal = document.getElementById('messageModal');
            if (event.target == modal) {
                closeModal();
            }
        }
    </script>

    <!-- message or error script (unchanged) -->
    {% if messages %}
    <script>
        document.addEventListener("DOMContentLoaded", function() {
            let msgText = "";
            {% for message in messages %}
                msgText += "{{ message|escapejs }}<br>";
            {% endfor %}
            if (msgText) showModal(msgText);
        });
    </script>
    {% endif %}

    <!-- HTMX error handling (unchanged) -->
    <script>
        document.body.addEventListener("htmx:responseError", function (evt) {
            showModal("HTTP 500 - Server unavailable. Please try again after some time.");
        });
        document.body.addEventListener("htmx:sendError", function (evt) {
            showModal("Unable to reach server. Check your connection and try again.");
        });
    </script>

    <!-- Add this tiny CSS to your style.css or inline -->
    <style>
        .loading-spinner.hidden { display: none; }
        .loading-spinner { color: #666; text-align: center; margin: 10px 0; font-style: italic; }
    </style>
</body>
</html>
```

---

### File: `login_backend/accounts/templates/dashboard.html`

```html
{% load static %}
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <title>Dashboard – {{ user.username }}</title>
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <link rel="stylesheet" href="{% static 'style.css' %}">
</head>
<body>

<nav>
  <ul>
    <li><a class="active" href="{% url 'accounts:dashboard' %}">DASHBOARD</a></li>
  </ul>
  <ul id="nav-right">
    <li><h3 class="username"> {{ user.username }}</h3></li>
    <li><a class="logout" href="{% url 'accounts:logout' %}">LOGOUT</a></li>
  </ul>
</nav>

<div class="container">
  <div class="card">
    <div class="dashboard-header">
      <div class="header-text">
        <div class="dashboard-greeting">
          {% if role %}{{ role }} Dashboard{% else %}Welcome{% endif %}
        </div>
        <div class="dashboard-username">@{{ user.username }}</div>
      </div>
      
      <div class="avatar-preview">
        {% if profile.profilepic %}
          <img src="{{ profile.profilepic.url }}" alt="Profile">
        {% else %}
          <img src="https://cdn-icons-png.flaticon.com/512/747/747376.png" alt="Default">
        {% endif %}
      </div>
    </div>
    
    <div class="dashboard-details">
      <h1>Profile Details</h1>
      <h2>Full Name: {{ user.full_name|default:"–" }}</h2>
      <h3>Email:  {{ user.email }}</h3>
      <h3>Department: {{ user.department|default:"–" }}</h3>
      <h3>Role: {{ role }}</h3>
      <h3>Class Section: {{ class_section|default:"Not assigned" }}</h3>
      <h3>Assigned Block: {{ assigned_block|default:"Not assigned" }}</h3>
      <h3>Email Verified: {{ is_email_verified|yesno:"Yes,No" }}</h3>
      <br>

      <h1>Report Summary (coming soon)</h1>
      <h3>Total Reports: {{ total_reports }}</h3>
      <h3>Open Reports: {{ open_reports }}</h3>
      <h3>Resolved Reports: {{ resolved_reports }}</h3>
    </div>
  </div>
</div>

<div id="messageModal" class="modal-overlay">
    <div class="modal-box">
        <div id="modalMessage" class="modal-message"></div>
        <button class="modal-close-btn" onclick="closeModal()">Close</button>
    </div>
</div>
<!---pop up script -->
<script>
    function showModal(msg) {
        const modal = document.getElementById('messageModal');
        const msgContainer = document.getElementById('modalMessage');
        msgContainer.innerHTML = msg;
        modal.style.display = 'flex';
        setTimeout(() => { modal.classList.add('show'); }, 10);
    }

    function closeModal() {
        const modal = document.getElementById('messageModal');
        modal.classList.remove('show');
        setTimeout(() => { modal.style.display = 'none'; }, 300);
    }
    
    window.onclick = function(event) {
        const modal = document.getElementById('messageModal');
        if (event.target == modal) {
            closeModal();
        }
    }
</script>
<!---message or error script -->
{% if messages %}
    <script>
        document.addEventListener("DOMContentLoaded", function() {
            let msgText = "";
            {% for message in messages %}
                msgText += "{{ message|escapejs }}<br>";
            {% endfor %}
            if (msgText) showModal(msgText);
        });
    </script>
{% endif %}

</body>
</html>
```

---

### File: `login_backend/accounts/templates/signup.html`

```html
{% load static %}
<!DOCTYPE html>
<html>
<head>
    <title>SIGN-UP</title>
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <link rel="stylesheet" href="{% static 'style.css' %}">
    <script src="https://unpkg.com/htmx.org@1.9.10"></script>
</head>
<body>
    <nav>
        <ul>
            <li><a href="{% url 'accounts:login' %}">LOGIN</a></li>
            <li><a class="active" href="{% url 'accounts:signup' %}">SIGN UP</a></li>
        </ul>
    </nav>
    <br>
    <div class="container">
        <div class="card" id="form-card">
            <h2>Sign Up</h2>

            <form method="POST" action="{% url 'accounts:signup' %}" enctype="multipart/form-data">
                
                {% csrf_token %}
                {% if form.non_field_errors %}
                    <div class="errorlist nonfield">
                        {% for error in form.non_field_errors %}
                            <span class="error">{{ error }}</span>
                        {% endfor %}
                    </div>
                {% endif %}

                <!-- Full Name -->
                <div class="input-group">
                    <label for="full_name">Full Name</label>
                    <input type="text"
                           id="full_name"
                           name="full_name"
                           placeholder="Enter your full name"
                           class="input-field"
                           value="{{ form.full_name.value|default_if_none:'' }}">
                    {% if form.full_name.errors %}
                        <div class="errorlist">
                            {% for error in form.full_name.errors %}
                                <span class="error">{{ error }}</span>
                            {% endfor %}
                        </div>
                    {% endif %}
                </div>

                <!-- Department -->
                <div class="input-group">
                    <label for="department">Department</label>
                    <input type="text"
                           id="department"
                           name="department"
                           placeholder="Enter your department (e.g. CSE, ECE)"
                           class="input-field"
                           value="{{ form.department.value|default_if_none:'' }}">
                    {% if form.department.errors %}
                        <div class="errorlist">
                            {% for error in form.department.errors %}
                                <span class="error">{{ error }}</span>
                            {% endfor %}
                        </div>
                    {% endif %}
                </div>

                <!-- Secret Code (visible for admin registration) -->
                <div class="input-group">
                    <label for="secret_code">Secret Code for Admin</label>
                    <input type="text"
                           id="secret_code"
                           name="secret_code"
                           placeholder="Admin secret code (leave blank if student)"
                           class="input-field"
                           value="{{ form.secret_code.value|default_if_none:'' }}">
                    <small style="color: #666; display: block; margin-top: 4px;">
                        Only use if you are registering as Maintenance Admin
                    </small>
                    {% if form.secret_code.errors %}
                        <div class="errorlist">
                            {% for error in form.secret_code.errors %}
                                <span class="error">{{ error }}</span>
                            {% endfor %}
                        </div>
                    {% endif %}
                </div>

                <!-- Email with your existing real-time check -->
                <div class="input-group">
                    <label for="email">Email</label>
                    <input type="email"
                           id="email"
                           name="email"
                           placeholder="Enter your Email id"
                           required
                           value="{{ form.email.value|default_if_none:'' }}"
                           hx-get="{% url 'accounts:check_email' %}"
                           hx-trigger="keyup changed delay:500ms"
                           hx-target=".email_conflict"
                           hx-include="[name='email']">
                    <div class="email_conflict"></div>
                    {% if form.email.errors %}
                        <div class="errorlist">
                            {% for error in form.email.errors %}
                                <span class="error">{{ error }}</span>
                            {% endfor %}
                        </div>
                    {% endif %}
                </div>

                <!-- Password -->
                <div class="input-group">
                    <label for="password1">Password</label>
                    <input type="password"
                           id="password1"
                           name="password1"
                           placeholder="Enter your password"
                           required>
                    {% if form.password1.errors %}
                        <div class="errorlist">
                            {% for error in form.password1.errors %}
                                <span class="error">{{ error }}</span>
                            {% endfor %}
                        </div>
                    {% endif %}
                </div>

                <!-- Confirm Password -->
                <div class="input-group">
                    <label for="password2">Confirm Password</label>
                    <input type="password"
                           id="password2"
                           name="password2"
                           placeholder="Confirm your password"
                           required>
                    <div class="password_conflict"></div>
                    {% if form.password2.errors %}
                        <div class="errorlist">
                            {% for error in form.password2.errors %}
                                <span class="error">{{ error }}</span>
                            {% endfor %}
                        </div>
                    {% endif %}
                </div>

                <!-- Profile Picture (kept as-is) -->
                <div class="input-group profile-upload">
                    <label for="profilepic">Profile Picture</label>
                    <label for="profilepic" class="avatar-preview">
                        <img id="avatar" src="https://cdn-icons-png.flaticon.com/512/747/747376.png" alt="profilePic" />
                    </label>
                    <input type="file" id="profilepic" name="profile_picture" accept="image/*" hidden/>
                    <button type="button" id="select-upload">Select image</button>
                    <br>
                    <button type="button" id="removebtn">remove image</button>
                </div>

                <!-- Tiny loading indicator (shows during submit) -->
                <div class="loading-spinner hidden">Creating account...</div>

                <button type="submit">Sign Up</button>
                <a href="{% url 'accounts:login' %}">already registered</a>
            </form>
        </div>
    </div>

    <!-- Your modal (kept 100% unchanged) -->
    <div id="messageModal" class="modal-overlay">
        <div class="modal-box">
            <div id="modalMessage" class="modal-message"></div>
            <button class="modal-close-btn" onclick="closeModal()">Close</button>
        </div>
    </div>

    <!-- All your scripts remain 100% unchanged -->
    <!-- password match check script -->
    <script>
        const p1 = document.getElementById("password1");
        const p2 = document.getElementById("password2");
        const division = document.querySelector(".password_conflict");
        function isAscii(str) {
            for (let i = 0; i < str.length; i++) {
                if (str.charCodeAt(i) > 127){
                    return false;
                }
            }
            return true;
        }
        function checkPassword() {
            if (p1.value.length > 0) {
                if (!isAscii(p1.value)) {
                    division.innerHTML = "<span class='error'>Password must not contain emojis</span>";
                    return;
                }
                if (p1.value.length < 8) {
                    division.innerHTML = "<span class='error'>Password must be at least 8 characters</span>";
                    return;
                }
                if (!/[A-Za-z]/.test(p1.value) || !/[0-9]/.test(p1.value)) {
                    division.innerHTML = "<span class='error'>Password must contain letters and numbers</span>";
                    return;
                }
            }
            if (p2.value.length > 0 && p2.value !== p1.value) {
                division.innerHTML = "<span class='error'>Passwords do not match</span>";
                return;
            }
            division.innerHTML = "";
        }
        p1.addEventListener("keyup", checkPassword);
        p2.addEventListener("keyup", checkPassword);
    </script>

    <!-- pop up script -->
    <script>
        function showModal(msg) {
            const modal = document.getElementById('messageModal');
            const msgContainer = document.getElementById('modalMessage');
            msgContainer.innerHTML = msg;
            modal.style.display = 'flex';
            setTimeout(() => { modal.classList.add('show'); }, 10);
        }
        function closeModal() {
            const modal = document.getElementById('messageModal');
            modal.classList.remove('show');
            setTimeout(() => { modal.style.display = 'none'; }, 300);
        }
        window.onclick = function(event) {
            const modal = document.getElementById('messageModal');
            if (event.target == modal) {
                closeModal();
            }
        }
    </script>

    <!-- message or error script -->
    {% if messages %}
    <script>
        document.addEventListener("DOMContentLoaded", function() {
            let msgText = "";
            {% for message in messages %}
                msgText += "{{ message|escapejs }}<br>";
            {% endfor %}
            if (msgText) showModal(msgText);
        });
    </script>
    {% endif %}

    <!-- image preview script -->
    <script>
        const fileInput = document.getElementById('profilepic');
        const avatarImg = document.getElementById('avatar');
        const removebtn = document.getElementById('removebtn');
        const selectbtn = document.getElementById('select-upload');
        fileInput.addEventListener('change', function(event) {
            const file = event.target.files[0];
            if (file) {
                const reader = new FileReader();
                reader.onload = function(e) {
                    avatarImg.src = e.target.result;
                };
                reader.readAsDataURL(file);
            }
        });
        selectbtn.addEventListener('click', function() {
            fileInput.click();
        });
        removebtn.addEventListener('click',function(){
            fileInput.value='';
            avatarImg.src='https://cdn-icons-png.flaticon.com/512/747/747376.png';
        });
    </script>

    <script>
        document.body.addEventListener("htmx:responseError", function (evt) {
            showModal("HTTP 500 - Server unavailable. Please try again after some time.");
        });
        document.body.addEventListener("htmx:sendError", function (evt) {
            showModal("Unable to reach server. Check your connection and try again.");
        });
    </script>

    <!-- Tiny CSS addition for loading (add to your style.css) -->
    <style>
        .loading-spinner.hidden { display: none; }
        .loading-spinner { color: #666; text-align: center; margin: 10px 0; font-style: italic; }
    </style>
</body>
</html>
```

---

### File: `login_backend/infrastructure/models.py`

```python
# infrastructure/models.py
from django.db import models
from django.core.exceptions import ValidationError
from django.utils.translation import gettext_lazy as _
from accounts.models import CustomUser


class Building(models.Model):
    name = models.CharField(
        max_length=100,
        unique=True,
        verbose_name="Building Name",
        help_text="Example: Main Block, Academic Block A, Science Wing, Hostel Block"
    )
    short_code = models.CharField(
        max_length=10,
        blank=True,
        unique=True,
        verbose_name="Short Code",
        help_text="Used in asset IDs (auto-filled if empty, e.g. 'MB' for Main Block)"
    )
    description = models.TextField(blank=True, verbose_name="Description")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['name']
        verbose_name = "Building"
        verbose_name_plural = "Buildings"

    def __str__(self):
        return self.name

    def clean(self):
        if not self.short_code and self.name:
            self.short_code = self.name[:2].upper()
        super().clean()


class Floor(models.Model):
    building = models.ForeignKey(
        Building,
        on_delete=models.PROTECT,  # ← important: prevent delete if floors exist
        related_name='floors',
        verbose_name="Building"
    )
    number = models.CharField(
        max_length=50,
        verbose_name="Floor Identifier",
        help_text="Example: Ground, 1st, 2nd, Basement-1, Terrace"
    )
    description = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ['building', 'number']
        ordering = ['building__name', 'number']
        verbose_name = "Floor"
        verbose_name_plural = "Floors"

    def __str__(self):
        return f"{self.number} – {self.building.name}"


class Classroom(models.Model):
    floor = models.ForeignKey(
        Floor,
        on_delete=models.PROTECT,  # ← protect if assets exist
        related_name='classrooms',
        verbose_name="Floor"
    )
    name = models.CharField(
        max_length=50,
        verbose_name="Classroom Code/Name",
        help_text="Example: S-203, C-101, Lab-1, Drawing Hall, Seminar Hall A"
    )
    capacity = models.PositiveIntegerField(
        null=True,
        blank=True,
        verbose_name="Seating Capacity"
    )
    is_exam_hall = models.BooleanField(
        default=False,
        verbose_name="Exam Hall?",
        help_text="Checked = higher priority for reports"
    )
    assigned_admin = models.ForeignKey(
        CustomUser,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        limit_choices_to={'role': 'maintenance'},
        related_name='assigned_classrooms',
        verbose_name="Assigned Maintenance Admin",
        help_text="Who is responsible for maintenance & reports here"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ['floor', 'name']
        ordering = ['name']
        verbose_name = "Classroom"
        verbose_name_plural = "Classrooms"

    def __str__(self):
        return f"{self.name} ({self.floor})"

    def clean(self):
        if self.assigned_admin and self.assigned_admin.role != 'maintenance':
            raise ValidationError("Assigned admin must have 'maintenance' role.")


class Asset(models.Model):
    ASSET_TYPES = (
        ('fan', 'Ceiling Fan'),
        ('light', 'Tube Light / LED'),
        ('projector', 'Projector'),
        ('board', 'Whiteboard / Blackboard'),
        ('ac', 'Air Conditioner'),
        ('chair', 'Chair / Desk'),
        ('clock', 'Wall Clock'),
        ('door', 'Door'),
        ('window', 'Window'),
        ('switch', 'Electrical Switch Board'),
        ('other', 'Other / Miscellaneous'),
    )

    classroom = models.ForeignKey(
        Classroom,
        on_delete=models.PROTECT,  # ← prevent delete if used in reports later
        related_name='assets',
        verbose_name="Classroom"
    )
    asset_type = models.CharField(
        max_length=20,
        choices=ASSET_TYPES,
        verbose_name="Type of Asset"
    )
    identifier = models.CharField(
        max_length=50,
        unique=True,
        editable=False,  # ← auto-generated, cannot edit
        verbose_name="Asset ID",
        help_text="Auto: TYPE-CLASSROOM-NUMBER (e.g. FAN-S203-01)"
    )
    position_x = models.FloatField(verbose_name="X Position (map)")
    position_y = models.FloatField(verbose_name="Y Position (map)")
    width = models.FloatField(default=60.0, verbose_name="Width (px)")
    height = models.FloatField(default=60.0, verbose_name="Height (px)")
    rotation = models.FloatField(default=0.0, verbose_name="Rotation (degrees)")
    description = models.CharField(max_length=200, blank=True)
    is_active = models.BooleanField(default=True, verbose_name="Currently Functional?")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['classroom__name', 'identifier']
        verbose_name = "Asset"
        verbose_name_plural = "Assets"

    def __str__(self):
        return f"{self.get_asset_type_display()} {self.identifier}"

    def save(self, *args, **kwargs):
        if not self.identifier:
            prefix = self.asset_type.upper()[:3]
            last_asset = Asset.objects.filter(
                classroom=self.classroom,
                asset_type=self.asset_type
            ).order_by('id').last()

            next_num = 1 if not last_asset else int(last_asset.identifier.split('-')[-1]) + 1
            self.identifier = f"{prefix}-{self.classroom.name}-{next_num:03d}"

        super().save(*args, **kwargs)
```

---

### File: `login_backend/infrastructure/__init__.py`

```python

```

---

### File: `login_backend/infrastructure/apps.py`

```python
from django.apps import AppConfig


class InfrastructureConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'infrastructure'

```

---

### File: `login_backend/infrastructure/admin.py`

```python
# infrastructure/admin.py
from django.contrib import admin
from django.utils.html import format_html
from .models import Building, Floor, Classroom, Asset


class AssetInline(admin.TabularInline):
    """Show assets compactly inside a Classroom page."""
    model = Asset
    extra = 0
    fields = ('asset_type', 'identifier', 'position_x', 'position_y', 'width', 'height', 'rotation', 'is_active')
    readonly_fields = ('identifier',)
    ordering = ('asset_type', 'identifier')
    show_change_link = True
    can_delete = True


@admin.register(Building)
class BuildingAdmin(admin.ModelAdmin):
    list_display = ('name', 'short_code', 'floor_count', 'created_at')
    search_fields = ('name', 'short_code')
    readonly_fields = ('created_at', 'updated_at')
    fieldsets = (
        (None, {'fields': ('name', 'short_code', 'description')}),
        ('Timestamps', {'fields': ('created_at', 'updated_at'), 'classes': ('collapse',)}),
    )

    @admin.display(description='Floors')
    def floor_count(self, obj):
        return obj.floors.count()


@admin.register(Floor)
class FloorAdmin(admin.ModelAdmin):
    list_display = ('number', 'building', 'classroom_count', 'created_at')
    list_filter = ('building',)
    search_fields = ('number', 'building__name')
    readonly_fields = ('created_at',)

    @admin.display(description='Classrooms')
    def classroom_count(self, obj):
        return obj.classrooms.count()


@admin.register(Classroom)
class ClassroomAdmin(admin.ModelAdmin):
    list_display = ('name', 'floor', 'assigned_admin', 'is_exam_hall', 'capacity', 'asset_count', 'id')
    list_filter = ('floor__building', 'is_exam_hall', 'assigned_admin')
    search_fields = ('name', 'floor__number', 'assigned_admin__username')
    raw_id_fields = ('assigned_admin',)
    readonly_fields = ('created_at', 'updated_at')
    inlines = [AssetInline]

    @admin.display(description='Assets')
    def asset_count(self, obj):
        count = obj.assets.count()
        return format_html('<span style="color: {}; font-weight:600">{}</span>',
                           '#4ade80' if count > 0 else '#64748b', count)


@admin.register(Asset)
class AssetAdmin(admin.ModelAdmin):
    list_display = ('identifier', 'colored_type', 'classroom', 'building_name', 'is_active')
    list_filter = (
        ('classroom__floor__building', admin.RelatedOnlyFieldListFilter),
        ('classroom', admin.RelatedOnlyFieldListFilter),
        'asset_type', 'is_active',
    )
    list_select_related = ('classroom', 'classroom__floor', 'classroom__floor__building')
    search_fields = ('identifier', 'classroom__name', 'description')
    readonly_fields = ('identifier', 'created_at')
    list_per_page = 40
    list_display_links = ('identifier', 'colored_type')

    fieldsets = (
        ('Asset Identity', {'fields': ('classroom', 'asset_type', 'identifier', 'description', 'is_active')}),
        ('Map Position', {'fields': (('position_x', 'position_y'), ('width', 'height', 'rotation'))}),
        ('Timestamps', {'fields': ('created_at',), 'classes': ('collapse',)}),
    )

    TYPE_COLORS = {
        'fan': '#bfdbfe', 'light': '#fef08a', 'board': '#bbf7d0',
        'projector': '#fed7aa', 'clock': '#fbcfe8', 'switch': '#d6d3d1',
        'door': '#c4b5a5', 'window': '#bae6fd', 'ac': '#99f6e4',
        'chair': '#e9d5ff', 'other': '#f1f5f9',
    }

    @admin.display(description='Type')
    def colored_type(self, obj):
        color = self.TYPE_COLORS.get(obj.asset_type, '#e2e8f0')
        return format_html(
            '<span style="background:{};border-radius:8px;padding:2px 10px;font-size:12px;font-weight:600">{}</span>',
            color, obj.get_asset_type_display()
        )

    @admin.display(description='Building')
    def building_name(self, obj):
        return obj.classroom.floor.building.name
```

---

### File: `login_backend/infrastructure/tests.py`

```python
from django.test import TestCase

# Create your tests here.

```

---

### File: `login_backend/infrastructure/urls.py`

```python
from django.urls import path
from . import views

app_name = 'infrastructure'

urlpatterns = [
    path('edit/<int:classroom_id>/', views.map_editor, name='map_editor'),
    path('save/<int:classroom_id>/', views.save_map, name='save_map'),
    path('assets/<int:classroom_id>/', views.get_classroom_assets, name='get_assets'),
    path('create-building/', views.create_building, name='create_building'),
    path('create-floor/', views.create_floor, name='create_floor'),
    path('create-classroom/', views.create_classroom, name='create_classroom'),
]
```

---

### File: `login_backend/infrastructure/views.py`

```python
import json
from django.shortcuts import render, get_object_or_404, redirect
from django.http import JsonResponse
from django.contrib.auth.decorators import login_required
from django.views.decorators.http import require_POST
from django.contrib import messages
from .models import Classroom, Asset, Building, Floor

@login_required
def map_editor(request, classroom_id):
    print("=== DEBUG: map_editor view called ===")
    print(f"Logged-in user: {request.user.email}")
    print(f"User role: {request.user.role}")

    classroom = get_object_or_404(Classroom, id=classroom_id)
    
    print(f"Classroom pk: {classroom.pk}")
    print(f"Classroom name: {classroom.name}")
    print(f"Classroom assigned_admin: {classroom.assigned_admin.email if classroom.assigned_admin else 'NONE'}")

    # Check permission - using your actual stored role
    if request.user.role != 'maintenance' or classroom.assigned_admin != request.user:
        print("Redirect would happen because role is:", request.user.role)
        return redirect('dashboard:maintenance')  # ← changed to your actual maintenance dashboard name
    else:
        print("Permission check PASSED! Role is:", request.user.role)

    # === This block must run when permission passes ===
    # Fetch assets
    assets = Asset.objects.filter(classroom=classroom)
    assets_list = []

    for asset in assets:
        assets_list.append({
            'id': asset.id,
            'asset_type': asset.asset_type,
            'position_x': float(asset.position_x),
            'position_y': float(asset.position_y),
            'width': float(asset.width),
            'height': float(asset.height),
            'rotation': float(asset.rotation or 0),
        })

    all_classrooms = Classroom.objects.select_related(
        'floor', 'floor__building'
    ).order_by('floor__building__name', 'floor__number', 'name')

    context = {
        'classroom': classroom,
        'assets_json': json.dumps(assets_list),  # pre-serialized JSON string
        'all_classrooms': all_classrooms,
    }
    return render(request, 'map_editor.html', context)


@login_required
def get_classroom_assets(request, classroom_id):
    """Returns JSON of all assets for any classroom — used by the Copy From preset feature."""
    if request.user.role != 'maintenance' and not request.user.is_superuser:
        return JsonResponse({'error': 'Permission denied'}, status=403)
    classroom = get_object_or_404(Classroom, id=classroom_id)
    assets = Asset.objects.filter(classroom=classroom)
    data = [{
        'asset_type': a.asset_type,
        'position_x': float(a.position_x),
        'position_y': float(a.position_y),
        'width': float(a.width),
        'height': float(a.height),
        'rotation': float(a.rotation or 0),
    } for a in assets]
    return JsonResponse({'assets': data, 'classroom_name': classroom.name})

@require_POST
@login_required
def save_map(request, classroom_id):
    if request.user.role != 'maintenance':
        return JsonResponse({'success': False, 'error': 'Permission denied'})
    
    classroom = get_object_or_404(Classroom, id=classroom_id)
    if classroom.assigned_admin != request.user:
        return JsonResponse({'success': False, 'error': 'Not assigned to this classroom'})
    
    try:
        data = json.loads(request.body)
        incoming_assets = data.get('assets', [])
        
        # Replace all existing assets (simple & safe for v1)
        Asset.objects.filter(classroom=classroom).delete()
        
        for item in incoming_assets:
            Asset.objects.create(
                classroom=classroom,
                asset_type=item['asset_type'],
                position_x=item['position_x'],
                position_y=item['position_y'],
                width=item['width'],
                height=item['height'],
                rotation=item['rotation'],
            )
        
        return JsonResponse({'success': True})
    
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)})


@require_POST
@login_required
def create_building(request):
    if not (request.user.role == 'maintenance' or request.user.is_superuser):
        messages.warning(request, "Only maintenance admins can create buildings.")
        return redirect('dashboard:maintenance')

    name = request.POST.get('name', '').strip()
    short_code = request.POST.get('short_code', '').strip()
    description = request.POST.get('description', '').strip()

    if not name:
        messages.error(request, "Building name is required.")
        return redirect('dashboard:maintenance')

    try:
        Building.objects.create(
            name=name,
            short_code=short_code,
            description=description,
        )
        messages.success(request, f"Building '{name}' created successfully.")
    except Exception as e:
        messages.error(request, f"Could not create building: {e}")

    return redirect('dashboard:maintenance')


@require_POST
@login_required
def create_floor(request):
    if not (request.user.role == 'maintenance' or request.user.is_superuser):
        messages.warning(request, "Only maintenance admins can create floors.")
        return redirect('dashboard:maintenance')

    building_id = request.POST.get('building_id')
    number = request.POST.get('number', '').strip()
    description = request.POST.get('description', '').strip()

    if not building_id or not number:
        messages.error(request, "Both building and floor identifier are required.")
        return redirect('dashboard:maintenance')

    building = get_object_or_404(Building, id=building_id)

    try:
        Floor.objects.create(
            building=building,
            number=number,
            description=description,
        )
        messages.success(request, f"Floor '{number}' created under {building.name}.")
    except Exception as e:
        messages.error(request, f"Could not create floor: {e}")

    return redirect('dashboard:maintenance')


@require_POST
@login_required
def create_classroom(request):
    if not (request.user.role == 'maintenance' or request.user.is_superuser):
        messages.warning(request, "Only maintenance admins can create classrooms.")
        return redirect('dashboard:maintenance')

    floor_id = request.POST.get('floor_id')
    name = request.POST.get('name', '').strip()
    capacity_raw = request.POST.get('capacity', '').strip()
    is_exam_hall = bool(request.POST.get('is_exam_hall'))

    if not floor_id or not name:
        messages.error(request, "Floor and classroom name are required.")
        return redirect('dashboard:maintenance')

    floor = get_object_or_404(Floor, id=floor_id)

    capacity = None
    if capacity_raw:
        try:
            capacity = int(capacity_raw)
        except ValueError:
            messages.error(request, "Capacity must be a number.")
            return redirect('dashboard:maintenance')

    try:
        Classroom.objects.create(
            floor=floor,
            name=name,
            capacity=capacity,
            is_exam_hall=is_exam_hall,
            assigned_admin=request.user,  # auto-assign to current maintenance admin
        )
        messages.success(
            request,
            f"Classroom '{name}' created on {floor.building.name} – {floor.number}."
        )
    except Exception as e:
        messages.error(request, f"Could not create classroom: {e}")

    return redirect('dashboard:maintenance')
```

---

### File: `login_backend/reports/models.py`

```python
# reports/models.py
from django.db import models
from django.utils import timezone
from django.core.exceptions import ValidationError
from django.utils.translation import gettext_lazy as _

from accounts.models import CustomUser
from infrastructure.models import Classroom, Asset


# ─────────────────────────────────────────────
# Choice Enumerations
# ─────────────────────────────────────────────

class ReportStatus(models.TextChoices):
    PENDING_CR  = "pending_cr",  "Pending CR Review"
    ACCEPTED    = "accepted",    "Accepted by CR"
    DECLINED    = "declined",    "Declined by CR"
    IN_PROGRESS = "in_progress", "In Progress"
    RESOLVED    = "resolved",    "Resolved"
    REJECTED    = "rejected",    "Rejected"


class ReportCriticality(models.TextChoices):
    LOW    = "low",    "Low"
    MEDIUM = "medium", "Medium"
    HIGH   = "high",   "High"


class IssueType(models.TextChoices):
    MAPPED = "mapped", "Mapped Asset"
    OTHER  = "other",  "Other / General"


# ─────────────────────────────────────────────
# Priority Score Calculator
# ─────────────────────────────────────────────

def calculate_priority_score(criticality, created_at, is_exam_hall, has_photo):
    """
    Priority score formula per project spec:
        base = low:1, medium:3, high:5
        age_bonus = min(days_old, 10)
        exam_multiplier = 2 if exam hall else 1
        photo_bonus = 1 if has photo else 0
        score = (base + age_bonus + photo_bonus) * exam_multiplier
    Higher = more urgent on admin dashboard.
    """
    base_map = {
        ReportCriticality.LOW:    1,
        ReportCriticality.MEDIUM: 3,
        ReportCriticality.HIGH:   5,
    }
    base = base_map.get(criticality, 1)

    days_old = (timezone.now() - created_at).days if created_at else 0
    age_bonus = min(days_old, 10)

    exam_multiplier = 2 if is_exam_hall else 1
    photo_bonus = 1 if has_photo else 0

    return (base + age_bonus + photo_bonus) * exam_multiplier


# ─────────────────────────────────────────────
# Report model
# ─────────────────────────────────────────────

class Report(models.Model):
    """
    Central report model. Every student complaint is stored here.

    Flow:
        Student submits → status = PENDING_CR
        If Mapped  → CR can only comment (cannot block) → always goes to admin
        If Other   → CR must Accept or Decline + mandatory comment → goes to admin regardless
        Admin sees all reports sorted by priority_score (desc).
        Admin changes status to IN_PROGRESS / RESOLVED / REJECTED.
    """

    # ── Who reported
    reported_by = models.ForeignKey(
        CustomUser,
        on_delete=models.PROTECT,
        related_name='reports',
        verbose_name='Reported By',
        limit_choices_to={'role': 'student'},
    )

    # ── Where it happened
    classroom = models.ForeignKey(
        Classroom,
        on_delete=models.PROTECT,
        related_name='reports',
        verbose_name='Classroom',
    )

    # ── Which asset (null = "Other" type report)
    asset = models.ForeignKey(
        Asset,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='reports',
        verbose_name='Asset (if mapped)',
        help_text='Leave blank for "Other" type reports.',
    )

    # ── Report type
    issue_type = models.CharField(
        max_length=10,
        choices=IssueType.choices,
        default=IssueType.OTHER,
        verbose_name='Issue Type',
    )

    # ── Description
    description = models.TextField(
        verbose_name='Description',
        help_text='Describe the issue clearly.',
    )

    # ── Evidence photo (optional)
    photo = models.ImageField(
        upload_to='report_photos/%Y/%m/',
        null=True,
        blank=True,
        verbose_name='Evidence Photo',
    )

    # ── Severity
    criticality = models.CharField(
        max_length=10,
        choices=ReportCriticality.choices,
        default=ReportCriticality.LOW,
        verbose_name='Criticality',
    )

    # ── Lifecycle status
    status = models.CharField(
        max_length=15,
        choices=ReportStatus.choices,
        default=ReportStatus.PENDING_CR,
        verbose_name='Status',
    )

    # ── CR response fields
    cr_comment = models.TextField(
        blank=True,
        verbose_name='CR Comment',
        help_text='Mandatory for CR when accepting or declining an Other report.',
    )

    # ── Admin priority score (auto-calculated on save)
    priority_score = models.IntegerField(
        default=0,
        editable=False,
        verbose_name='Priority Score',
        help_text='Auto-calculated. Higher = more urgent.',
    )

    # ── Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-priority_score', '-created_at']
        verbose_name = 'Report'
        verbose_name_plural = 'Reports'
        indexes = [
            models.Index(fields=['status']),
            models.Index(fields=['classroom']),
            models.Index(fields=['reported_by']),
            models.Index(fields=['-priority_score']),
        ]

    def __str__(self):
        return f"[{self.get_status_display()}] {self.get_issue_type_display()} – {self.classroom.name} by {self.reported_by.username}"

    def save(self, *args, **kwargs):
        """
        Recalculate priority score every time the report is saved.
        On creation, created_at is not yet set, so we use timezone.now() as approximation.
        """
        timestamp = self.created_at if self.created_at else timezone.now()
        self.priority_score = calculate_priority_score(
            criticality=self.criticality,
            created_at=timestamp,
            is_exam_hall=self.classroom.is_exam_hall,
            has_photo=bool(self.photo),
        )
        super().save(*args, **kwargs)

    def clean(self):
        super().clean()
        # Mapped reports must have an asset
        if self.issue_type == IssueType.MAPPED and not self.asset:
            raise ValidationError(_("Mapped reports must have an asset selected."))
        # Asset must belong to the selected classroom
        if self.asset and self.asset.classroom != self.classroom:
            raise ValidationError(_("Selected asset does not belong to the selected classroom."))

    # ── Convenience properties
    @property
    def is_pending(self):
        return self.status == ReportStatus.PENDING_CR

    @property
    def is_resolved(self):
        return self.status == ReportStatus.RESOLVED

    @property
    def is_active(self):
        """Active = not yet resolved or rejected."""
        return self.status not in (ReportStatus.RESOLVED, ReportStatus.REJECTED)

    @property
    def check_is_in_progress(self):
        return self.status == ReportStatus.IN_PROGRESS
        
    @property
    def check_is_resolved(self):
        return self.status == ReportStatus.RESOLVED

    @property
    def check_is_rejected(self):
        return self.status == ReportStatus.REJECTED

    @property
    def status_css_class(self):
        classes = {
            'pending_cr': 'b-pending',
            'accepted': 'b-accepted',
            'declined': 'b-declined',
            'in_progress': 'b-inprog',
            'resolved': 'b-resolved',
            'rejected': 'b-rejected'
        }
        return classes.get(self.status, 'b-low')

    @property
    def criticality_css_class(self):
        classes = {
            'high': 'b-high',
            'medium': 'b-medium',
            'low': 'b-low'
        }
        return classes.get(self.criticality, 'b-low')

    @property
    def assigned_admin(self):
        """Convenience: which admin is responsible for this classroom."""
        return self.classroom.assigned_admin

```

---

### File: `login_backend/reports/__init__.py`

```python

```

---

### File: `login_backend/reports/apps.py`

```python
from django.apps import AppConfig


class ReportsConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'reports'
    verbose_name = 'Reports'

```

---

### File: `login_backend/reports/forms.py`

```python
# reports/forms.py
from django import forms
from .models import Report, ReportCriticality, IssueType, ReportStatus
from infrastructure.models import Classroom, Asset


class ReportSubmitForm(forms.ModelForm):
    """
    Form used by students to submit a report.
    The 'reported_by' and 'classroom' fields are set in the view (not shown to user).
    'asset' is set via the map click (or left blank for Other).
    """

    description = forms.CharField(
        widget=forms.Textarea(attrs={
            'rows': 4,
            'placeholder': 'Describe the issue clearly...',
            'class': 'themed-input',
        }),
        label='Description',
    )

    criticality = forms.ChoiceField(
        choices=ReportCriticality.choices,
        initial=ReportCriticality.LOW,
        widget=forms.Select(attrs={'class': 'themed-select'}),
        label='How severe is this issue?',
    )

    photo = forms.ImageField(
        required=False,
        widget=forms.FileInput(attrs={'class': 'themed-file', 'accept': 'image/*'}),
        label='Evidence Photo (optional)',
    )

    class Meta:
        model = Report
        fields = ['description', 'criticality', 'photo']

    def __init__(self, *args, classroom=None, asset=None, issue_type=None, **kwargs):
        super().__init__(*args, **kwargs)
        self._classroom = classroom
        self._asset = asset
        self._issue_type = issue_type or (
            IssueType.MAPPED if asset else IssueType.OTHER
        )

    def save(self, user, commit=True):
        report = super().save(commit=False)
        report.reported_by = user
        report.classroom = self._classroom
        report.asset = self._asset
        report.issue_type = self._issue_type
        if commit:
            report.save()
        return report


class CRModerateForm(forms.Form):
    """
    Used by CR to Accept or Decline an "Other" report.
    CR comment is MANDATORY per spec.
    """
    ACTION_CHOICES = [
        ('accepted', 'Accept — forward to admin'),
        ('declined', 'Decline — reject this report'),
    ]

    action = forms.ChoiceField(
        choices=ACTION_CHOICES,
        widget=forms.RadioSelect(),
        label='Your Decision',
    )

    cr_comment = forms.CharField(
        widget=forms.Textarea(attrs={
            'rows': 3,
            'placeholder': 'Mandatory: explain your decision...',
            'class': 'themed-input',
        }),
        label='Comment (mandatory)',
        min_length=10,
        error_messages={
            'min_length': 'Comment must be at least 10 characters.',
            'required': 'A comment is mandatory when moderating a report.',
        },
    )


class AdminStatusForm(forms.Form):
    """
    Used by Maintenance Admin to change the status of a report.
    Admin can set: InProgress, Resolved, Rejected.
    """
    STATUS_CHOICES = [
        (ReportStatus.IN_PROGRESS, 'Mark as In Progress'),
        (ReportStatus.RESOLVED,    'Mark as Resolved'),
        (ReportStatus.REJECTED,    'Reject this Report'),
    ]

    new_status = forms.ChoiceField(
        choices=STATUS_CHOICES,
        widget=forms.Select(attrs={'class': 'themed-select'}),
        label='New Status',
    )


class ReportEditForm(forms.ModelForm):
    """
    Used by students to edit their own pending report.
    Only description, criticality and photo can be changed after submission.
    Classroom and asset are locked once submitted.
    """

    description = forms.CharField(
        widget=forms.Textarea(attrs={
            'rows': 4,
            'placeholder': 'Describe the issue clearly...',
            'class': 'themed-input',
        }),
        label='Description',
    )

    criticality = forms.ChoiceField(
        choices=ReportCriticality.choices,
        widget=forms.Select(attrs={'class': 'themed-select'}),
        label='How severe is this issue?',
    )

    photo = forms.ImageField(
        required=False,
        widget=forms.FileInput(attrs={'class': 'themed-file', 'accept': 'image/*'}),
        label='Evidence Photo (optional)',
        help_text='Leave blank to keep the existing photo.',
    )

    clear_photo = forms.BooleanField(
        required=False,
        label='Remove existing photo',
    )

    class Meta:
        model = Report
        fields = ['description', 'criticality', 'photo']

```

---

### File: `login_backend/reports/admin.py`

```python
# reports/admin.py
from django.contrib import admin
from django.utils.html import format_html
from .models import Report


@admin.register(Report)
class ReportAdmin(admin.ModelAdmin):
    list_display = (
        'id', 'get_reporter', 'classroom', 'asset',
        'issue_type', 'get_criticality_badge', 'get_status_badge',
        'priority_score', 'created_at',
    )
    list_filter = ('status', 'criticality', 'issue_type', 'classroom__floor__building')
    search_fields = (
        'reported_by__username', 'reported_by__full_name',
        'reported_by__email', 'classroom__name', 'description',
    )
    readonly_fields = ('priority_score', 'created_at', 'updated_at')
    ordering = ('-priority_score', '-created_at')
    list_select_related = ('reported_by', 'classroom', 'classroom__floor',
                           'classroom__floor__building', 'asset')
    list_per_page = 30

    fieldsets = (
        ('Report Info', {
            'fields': ('reported_by', 'classroom', 'asset', 'issue_type', 'description', 'photo')
        }),
        ('Status & Priority', {
            'fields': ('criticality', 'status', 'priority_score')
        }),
        ('CR Response', {
            'fields': ('cr_comment',)
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )

    STATUS_COLORS = {
        'pending_cr':   ('#fbbf24', '#1c1400'),
        'accepted':     ('#4ade80', '#052e16'),
        'declined':     ('#f87171', '#1f0000'),
        'in_progress':  ('#60a5fa', '#0c1a2e'),
        'resolved':     ('#a3e635', '#1a2e05'),
        'closed':       ('#94a3b8', '#0f172a'),
    }
    CRIT_COLORS = {
        'low':    ('#bbf7d0', '#052e16'),
        'medium': ('#fef08a', '#1c1100'),
        'high':   ('#fca5a5', '#1c0000'),
    }

    @admin.display(description='Reporter', ordering='reported_by__username')
    def get_reporter(self, obj):
        u = obj.reported_by
        name = u.full_name or '—'
        return format_html(
            '<strong>{}</strong><br><small style="color:#64748b">{}</small>',
            u.username, name
        )

    @admin.display(description='Criticality', ordering='criticality')
    def get_criticality_badge(self, obj):
        bg, fg = self.CRIT_COLORS.get(obj.criticality, ('#e2e8f0', '#0f172a'))
        return format_html(
            '<span style="background:{};color:{};border-radius:8px;padding:2px 10px;font-size:12px;font-weight:700">{}</span>',
            bg, fg, obj.get_criticality_display()
        )

    @admin.display(description='Status', ordering='status')
    def get_status_badge(self, obj):
        bg, fg = self.STATUS_COLORS.get(obj.status, ('#e2e8f0', '#0f172a'))
        return format_html(
            '<span style="background:{};color:{};border-radius:8px;padding:2px 10px;font-size:12px;font-weight:700">{}</span>',
            bg, fg, obj.get_status_display()
        )

```

---

### File: `login_backend/reports/urls.py`

```python
# reports/urls.py
from django.urls import path
from . import views

app_name = 'reports'

urlpatterns = [
    # Student flow
    path('select-classroom/',                             views.select_classroom,   name='select_classroom'),
    path('classroom/<int:classroom_id>/map/',             views.classroom_map_view, name='classroom_map'),
    path('submit/<int:classroom_id>/',                    views.submit_report,      name='submit_report'),
    path('submit/<int:classroom_id>/<int:asset_id>/',     views.submit_report,      name='submit_report_asset'),
    path('my-reports/',                                   views.my_reports,         name='my_reports'),
    path('my-reports/<int:report_id>/edit/',              views.edit_report,        name='edit_report'),
    path('my-reports/<int:report_id>/delete/',            views.delete_report,      name='delete_report'),

    # CR flow
    path('cr/moderate/',                                  views.cr_moderate,        name='cr_moderate'),
    path('cr/decide/<int:report_id>/',                    views.cr_submit_decision, name='cr_submit_decision'),

    path('admin/all/',                                    views.admin_reports,       name='admin_reports'),
    path('admin/pdf/',                                    views.admin_report_pdf,    name='admin_report_pdf'),
    path('admin/update-status/<int:report_id>/',          views.admin_update_status, name='admin_update_status'),
    path('admin/transfer-classroom/<int:classroom_id>/',  views.transfer_classroom,  name='transfer_classroom'),
]

```

---

### File: `login_backend/reports/views.py`

```python
# reports/views.py
import json
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.http import JsonResponse
from django.views.decorators.http import require_POST

from accounts.models import CustomUser, ClassSection
from infrastructure.models import Classroom, Asset
from .models import Report, ReportStatus, IssueType, calculate_priority_score
from .forms import ReportSubmitForm, CRModerateForm, AdminStatusForm, ReportEditForm


# ─────────────────────────────────────────────────────────────────
# STUDENT — Step 1: Select a Classroom
# ─────────────────────────────────────────────────────────────────

@login_required
def select_classroom(request):
    """
    Student sees all classrooms in the college, grouped by building/floor.
    They pick one to open its asset map.
    """
    classrooms = Classroom.objects.select_related(
        'floor', 'floor__building'
    ).order_by('floor__building__name', 'floor__number', 'name')

    # Group by building for clean display in template
    buildings = {}
    for c in classrooms:
        bname = c.floor.building.name
        if bname not in buildings:
            buildings[bname] = {'floors': {}}
        fname = c.floor.number
        if fname not in buildings[bname]['floors']:
            buildings[bname]['floors'][fname] = []
        buildings[bname]['floors'][fname].append(c)

    context = {
        'page_title': 'Select Classroom',
        'buildings': buildings,
    }
    return render(request, 'reports/select_classroom.html', context)


# ─────────────────────────────────────────────────────────────────
# STUDENT — Step 2: View Classroom Map (read-only) + click to report
# ─────────────────────────────────────────────────────────────────

@login_required
def classroom_map_view(request, classroom_id):
    """
    Student sees a read-only Fabric.js canvas of the classroom.
    All assets are shown. Clicking an asset goes to the report form.
    "Other" button at bottom also opens the form with no asset.
    """
    classroom = get_object_or_404(Classroom, id=classroom_id)

    assets = Asset.objects.filter(classroom=classroom, is_active=True)
    assets_list = []
    for asset in assets:
        # Check if this asset already has an active (unresolved) report
        has_active_report = Report.objects.filter(
            asset=asset,
            status__in=[
                ReportStatus.PENDING_CR,
                ReportStatus.ACCEPTED,
                ReportStatus.IN_PROGRESS,
            ]
        ).exists()

        assets_list.append({
            'id': asset.id,
            'identifier': asset.identifier,
            'asset_type': asset.asset_type,
            'label': asset.asset_type[0].upper() + asset.asset_type[1:],  # matches map_editor: "fan"→"Fan"
            'position_x': float(asset.position_x),
            'position_y': float(asset.position_y),
            'width': float(asset.width),
            'height': float(asset.height),
            'rotation': float(asset.rotation or 0),
            'has_active_report': has_active_report,   # grays out the asset on canvas
        })

    context = {
        'classroom': classroom,
        'assets_json': json.dumps(assets_list),  # pre-serialized, safe to dump straight into JS
        'report_submit_base_url': f'/reports/submit/{classroom_id}/',
    }
    return render(request, 'reports/classroom_map.html', context)


# ─────────────────────────────────────────────────────────────────
# STUDENT — Step 3: Submit Report
# ─────────────────────────────────────────────────────────────────

@login_required
def submit_report(request, classroom_id, asset_id=None):
    """
    GET  → show the report submission form.
    POST → validate, duplicate-check, save.

    If asset_id is provided  → issue_type = MAPPED
    If asset_id is None      → issue_type = OTHER
    """
    classroom = get_object_or_404(Classroom, id=classroom_id)
    asset = None
    issue_type = IssueType.OTHER

    if asset_id:
        asset = get_object_or_404(Asset, id=asset_id, classroom=classroom)
        issue_type = IssueType.MAPPED

        # ── Duplicate active report check (spec rule)
        existing = Report.objects.filter(
            asset=asset,
            status__in=[
                ReportStatus.PENDING_CR,
                ReportStatus.ACCEPTED,
                ReportStatus.IN_PROGRESS,
            ]
        ).first()

        if existing:
            messages.warning(
                request,
                f"An active report already exists for {asset.identifier} "
                f"(Status: {existing.get_status_display()}). "
                "No duplicate reports are allowed until the current one is resolved."
            )
            return redirect('reports:classroom_map', classroom_id=classroom_id)

    if request.method == 'POST':
        form = ReportSubmitForm(
            request.POST, request.FILES,
            classroom=classroom, asset=asset, issue_type=issue_type,
        )
        if form.is_valid():
            report = form.save(user=request.user, commit=True)
            messages.success(
                request,
                f"Report submitted successfully! Your report ID is #{report.id}. "
                "It is now pending CR review."
            )
            return redirect('reports:my_reports')
        else:
            messages.error(request, "Please fix the errors below.")
    else:
        form = ReportSubmitForm(
            classroom=classroom, asset=asset, issue_type=issue_type,
        )

    context = {
        'page_title': 'Submit Report',
        'form': form,
        'classroom': classroom,
        'asset': asset,
        'issue_type': issue_type,
        # Plain string for template comparison — avoids form.field.value == 'x' parsing issues
        'selected_criticality': form['criticality'].value() or 'low',
    }
    return render(request, 'reports/submit_report.html', context)


# ─────────────────────────────────────────────────────────────────
# STUDENT — My Reports
# ─────────────────────────────────────────────────────────────────

@login_required
def my_reports(request):
    """Student sees only their own reports and their current status."""
    reports = Report.objects.filter(
        reported_by=request.user
    ).select_related('classroom', 'asset').order_by('-created_at')

    context = {
        'page_title': 'My Reports',
        'reports': reports,
    }
    return render(request, 'reports/my_reports.html', context)


# ─────────────────────────────────────────────────────────────────
# STUDENT — Edit Report
# ─────────────────────────────────────────────────────────────────

@login_required
def edit_report(request, report_id):
    """
    Student can edit their own report ONLY while it is still pending_cr.
    Once the CR (or admin) has acted, the report is locked.
    Editable fields: description, criticality, photo.
    """
    report = get_object_or_404(Report, id=report_id, reported_by=request.user)

    # Guard: only editable when still awaiting CR review
    if report.status != ReportStatus.PENDING_CR:
        messages.warning(
            request,
            "This report can no longer be edited because it has already been reviewed."
        )
        return redirect('reports:my_reports')

    if request.method == 'POST':
        form = ReportEditForm(request.POST, request.FILES, instance=report)
        if form.is_valid():
            edited = form.save(commit=False)
            # Handle photo removal checkbox
            if form.cleaned_data.get('clear_photo'):
                if edited.photo:
                    edited.photo.delete(save=False)
                edited.photo = None
            elif not request.FILES.get('photo'):
                # No new file uploaded — keep the existing photo
                edited.photo = report.photo
            edited.save()  # triggers priority_score recalculation
            messages.success(request, f"Report #{report.id} updated successfully.")
            return redirect('reports:my_reports')
        else:
            messages.error(request, "Please fix the errors below.")
    else:
        form = ReportEditForm(instance=report)

    context = {
        'page_title': 'Edit Report',
        'form': form,
        'report': report,
        'selected_criticality': form['criticality'].value() or 'low',
    }
    return render(request, 'reports/edit_report.html', context)


# ─────────────────────────────────────────────────────────────────
# STUDENT — Delete Report
# ─────────────────────────────────────────────────────────────────

@login_required
@require_POST
def delete_report(request, report_id):
    """
    Student can delete their own report ONLY while it is still pending_cr.
    Uses POST to prevent accidental deletion via GET links.
    """
    report = get_object_or_404(Report, id=report_id, reported_by=request.user)

    if report.status != ReportStatus.PENDING_CR:
        messages.warning(
            request,
            "This report cannot be deleted because it has already been reviewed."
        )
        return redirect('reports:my_reports')

    report_id_display = report.id
    # Delete associated photo file if present
    if report.photo:
        report.photo.delete(save=False)
    report.delete()
    messages.success(request, f"Report #{report_id_display} has been deleted.")
    return redirect('reports:my_reports')


# ─────────────────────────────────────────────────────────────────
# CR — Moderate "Other" Reports
# ─────────────────────────────────────────────────────────────────

@login_required
def cr_moderate(request):
    """
    CR sees reports for the classroom assigned to their section.
    Routing rule: a report goes to the CR of the CLASSROOM being reported,
    not the CR of the reporting student's section.
    """
    if request.user.role != 'cr':
        messages.warning(request, "Access restricted to Class Representatives.")
        return redirect('dashboard:home')

    # managed_section works for both CR1 and CR2 positions
    managed_class = request.user.managed_section
    if not managed_class:
        messages.info(request, "You are not assigned to a class section yet.")
        return redirect('dashboard:home')

    assigned_classroom = managed_class.assigned_classroom  # may be None

    # ── KEY FIX: filter by the CLASSROOM being reported, not by the reporter's section ──
    # Any student anywhere in the college who reports THIS classroom → goes to THIS CR.
    if assigned_classroom:
        reports_qs = Report.objects.filter(classroom=assigned_classroom)
    else:
        # No classroom assigned yet — show nothing, display warning in template
        reports_qs = Report.objects.none()

    # ALL pending reports for this classroom
    other_pending = reports_qs.filter(
        status=ReportStatus.PENDING_CR,
    ).select_related('reported_by', 'classroom', 'asset').order_by('-created_at')

    # Previously decided — last 30
    other_decided = reports_qs.filter(
        status__in=[ReportStatus.ACCEPTED, ReportStatus.DECLINED],
    ).select_related('reported_by', 'classroom', 'asset').order_by('-created_at')[:30]

    # In progress / resolved history
    mapped_reports = reports_qs.filter(
        status__in=[ReportStatus.IN_PROGRESS, ReportStatus.RESOLVED, ReportStatus.REJECTED],
    ).select_related('reported_by', 'classroom', 'asset').order_by('-created_at')[:20]

    context = {
        'page_title': 'CR Moderation Panel',
        'other_pending': other_pending,
        'other_decided': other_decided,
        'mapped_reports': mapped_reports,
        'managed_class': managed_class,
        'assigned_classroom': assigned_classroom,
        'no_classroom_assigned': assigned_classroom is None,
    }
    return render(request, 'reports/cr_moderate.html', context)


@login_required
@require_POST
def cr_submit_decision(request, report_id):
    """
    Handles CR's Accept/Decline POST for a specific report.
    Ownership check: the report must be for the classroom assigned to this CR's section.
    """
    if request.user.role != 'cr':
        messages.warning(request, "Access restricted.")
        return redirect('dashboard:home')

    report = get_object_or_404(
        Report, id=report_id,
        status=ReportStatus.PENDING_CR,
    )

    # Validate: the report's classroom must match the CR's assigned classroom
    managed_class = request.user.managed_section
    if not managed_class or managed_class.assigned_classroom != report.classroom:
        messages.error(request, "This report is not for your assigned classroom.")
        return redirect('reports:cr_moderate')

    form = CRModerateForm(request.POST)
    if form.is_valid():
        action = form.cleaned_data['action']
        cr_comment = form.cleaned_data['cr_comment']

        report.cr_comment = cr_comment
        report.status = action   # 'accepted' or 'declined'
        report.save()

        messages.success(
            request,
            f"Report #{report.id} has been {'accepted' if action == 'accepted' else 'declined'}. "
            "The report will still be visible to the Maintenance Admin."
        )
    else:
        for field, errors in form.errors.items():
            for error in errors:
                messages.error(request, f"{error}")

    return redirect('reports:cr_moderate')


# ─────────────────────────────────────────────────────────────────
# MAINTENANCE ADMIN — Priority Reports Dashboard
# ─────────────────────────────────────────────────────────────────

@login_required
def admin_reports(request):
    """
    Maintenance admin sees their classroom reports sorted by priority_score.
    Supports filters: status, criticality, classroom, building, text search.
    Priority tiers: Critical (≥20), High (12-19), Medium (6-11), Low (<6).

    NOTE: priority_score in the DB is computed once at save time and grows
    stale as reports age (age_bonus increases daily).  We refresh all active
    reports' live scores here so that both the chart AND the list always show
    correct, up-to-date values.
    """
    if not (request.user.role == 'maintenance' or request.user.is_superuser):
        messages.warning(request, "Access restricted to Maintenance Admins.")
        return redirect('dashboard:home')

    from infrastructure.models import Building, Asset
    from django.db.models import Q

    # Base queryset — superadmin sees all, admin sees their classrooms
    if request.user.is_superuser:
        base_qs = Report.objects.all()
        all_classrooms_qs = Classroom.objects.select_related('floor', 'floor__building').order_by('floor__building__name', 'name')
    else:
        base_qs = Report.objects.filter(classroom__assigned_admin=request.user)
        all_classrooms_qs = Classroom.objects.filter(assigned_admin=request.user).select_related('floor', 'floor__building').order_by('floor__building__name', 'name')

    all_buildings_qs = Building.objects.filter(floors__classrooms__in=all_classrooms_qs).distinct().order_by('name')
    all_admins = CustomUser.objects.filter(role='maintenance').order_by('username') if request.user.is_superuser else None

    # GET filters
    f_status      = request.GET.get('status', '').strip()
    f_criticality = request.GET.get('criticality', '').strip()
    f_classroom   = request.GET.get('classroom', '').strip()
    f_building    = request.GET.get('building', '').strip()
    f_search      = request.GET.get('q', '').strip()

    reports = base_qs
    if f_status:      reports = reports.filter(status=f_status)
    if f_criticality: reports = reports.filter(criticality=f_criticality)
    if f_classroom:   reports = reports.filter(classroom_id=f_classroom)
    if f_building:    reports = reports.filter(classroom__floor__building_id=f_building)
    if f_search:
        reports = reports.filter(
            Q(description__icontains=f_search) |
            Q(reported_by__username__icontains=f_search) |
            Q(reported_by__full_name__icontains=f_search) |
            Q(classroom__name__icontains=f_search)
        )

    reports = reports.select_related(
        'reported_by', 'classroom', 'classroom__floor',
        'classroom__floor__building', 'asset'
    ).order_by('-priority_score', '-created_at')

    # ── Live priority tier counts for chart ─────────────────────────────────
    # priority_score in DB is computed once at save time; the age_bonus grows
    # daily so it goes stale.  We recompute each active report's live score
    # in pure Python here — no DB writes needed — and bucket into tiers.
    ACTIVE_STATUSES = ['pending_cr', 'accepted', 'in_progress']
    active_reports_qs = base_qs.filter(status__in=ACTIVE_STATUSES).select_related(
        'classroom', 'asset'
    )

    tier_critical = tier_high = tier_medium = tier_low = 0
    for rpt in active_reports_qs:
        live_score = calculate_priority_score(
            criticality=rpt.criticality,
            created_at=rpt.created_at,
            is_exam_hall=rpt.classroom.is_exam_hall,
            has_photo=bool(rpt.photo),
        )
        if live_score >= 20:
            tier_critical += 1
        elif live_score >= 12:
            tier_high += 1
        elif live_score >= 6:
            tier_medium += 1
        else:
            tier_low += 1
    # ── End tier count ───────────────────────────────────────────────────────

    # Criticality distribution — active reports grouped by the criticality
    # field the student selected (High / Medium / Low).  This is what the
    # admin intuitively understands as the priority breakdown and is used
    # for the "Active Reports by Priority" doughnut chart.
    criticality_counts = {
        'high':   base_qs.filter(criticality='high',   status__in=ACTIVE_STATUSES).count(),
        'medium': base_qs.filter(criticality='medium', status__in=ACTIVE_STATUSES).count(),
        'low':    base_qs.filter(criticality='low',    status__in=ACTIVE_STATUSES).count(),
    }

    # Status distribution counts for the status chart
    status_counts = {
        'pending':     base_qs.filter(status='pending_cr').count(),
        'accepted':    base_qs.filter(status='accepted').count(),
        'in_progress': base_qs.filter(status='in_progress').count(),
        'resolved':    base_qs.filter(status='resolved').count(),
        'declined':    base_qs.filter(status='declined').count(),
        'rejected':    base_qs.filter(status='rejected').count(),
    }

    # Asset health counts
    classroom_ids = list(all_classrooms_qs.values_list('id', flat=True))
    total_assets   = Asset.objects.filter(classroom__in=classroom_ids, is_active=True).count()
    faulty_asset_ids = Report.objects.filter(
        classroom__in=classroom_ids,
        status__in=['pending_cr', 'accepted', 'in_progress'],
        asset__isnull=False,
    ).values_list('asset_id', flat=True).distinct()
    faulty_assets  = len(faulty_asset_ids)
    healthy_assets = max(total_assets - faulty_assets, 0)

    context = {
        'page_title': 'Priority Reports Dashboard',
        'reports': reports,
        'all_admins': all_admins,
        # Criticality counts for the priority chart
        'criticality_counts': criticality_counts,
        # Status distribution for chart
        'status_counts': status_counts,
        # Asset health
        'total_assets':   total_assets,
        'healthy_assets': healthy_assets,
        'faulty_assets':  faulty_assets,
        # Active filters
        'f_status': f_status,
        'f_criticality': f_criticality,
        'f_classroom': f_classroom,
        'f_building': f_building,
        'f_search': f_search,
        # Formatter-proof context objects
        'report_statuses': [
            {'val': k, 'label': v, 'sel': str(k) == str(f_status)}
            for k, v in [('pending_cr','Pending CR'), ('accepted','Accepted'), ('in_progress','In Progress'), ('resolved','Resolved'), ('declined','Declined')]
        ],
        'criticalities': [
            {'val': k, 'label': v, 'sel': str(k) == str(f_criticality)}
            for k, v in [('low','Low'), ('medium','Medium'), ('high','High')]
        ],
        'all_classrooms': [
            {'id': c.id, 'name': c.name, 'sel': str(c.id) == str(f_classroom)}
            for c in all_classrooms_qs
        ],
        'all_buildings': [
            {'id': b.id, 'name': b.name, 'sel': str(b.id) == str(f_building)}
            for b in all_buildings_qs
        ],
    }
    return render(request, 'reports/admin_reports.html', context)


@login_required
@require_POST
def admin_update_status(request, report_id):
    """Maintenance Admin changes a report's status."""
    if not (request.user.role == 'maintenance' or request.user.is_superuser):
        messages.warning(request, "Access restricted.")
        return redirect('dashboard:home')

    report = get_object_or_404(Report, id=report_id)

    if not request.user.is_superuser and report.classroom.assigned_admin != request.user:
        messages.error(request, "This report is not in your assigned area.")
        return redirect('reports:admin_reports')

    form = AdminStatusForm(request.POST)
    if form.is_valid():
        new_status = form.cleaned_data['new_status']
        report.status = new_status
        report.save()
        messages.success(request, f"Report #{report.id} status updated to: {report.get_status_display()}")
    else:
        messages.error(request, "Invalid status selection.")

    return redirect('reports:admin_reports')


# ─────────────────────────────────────────────────────────────────
# MAINTENANCE ADMIN — Download PDF Report
# ─────────────────────────────────────────────────────────────────

@login_required
def admin_report_pdf(request):
    """Generates a printable / save-as-PDF page for the admin's reports."""
    if not (request.user.role == 'maintenance' or request.user.is_superuser):
        messages.warning(request, "Access restricted to Maintenance Admins.")
        return redirect('dashboard:home')

    from infrastructure.models import Building, Asset
    from django.db.models import Q

    if request.user.is_superuser:
        base_qs = Report.objects.all()
        all_classrooms_qs = Classroom.objects.select_related('floor', 'floor__building')
    else:
        base_qs = Report.objects.filter(classroom__assigned_admin=request.user)
        all_classrooms_qs = Classroom.objects.filter(assigned_admin=request.user).select_related('floor', 'floor__building')

    # Honour any filters passed via GET so admin can print a filtered set too
    f_status      = request.GET.get('status', '').strip()
    f_criticality = request.GET.get('criticality', '').strip()
    f_classroom   = request.GET.get('classroom', '').strip()
    f_building    = request.GET.get('building', '').strip()
    f_search      = request.GET.get('q', '').strip()

    reports = base_qs
    if f_status:      reports = reports.filter(status=f_status)
    if f_criticality: reports = reports.filter(criticality=f_criticality)
    if f_classroom:   reports = reports.filter(classroom_id=f_classroom)
    if f_building:    reports = reports.filter(classroom__floor__building_id=f_building)
    if f_search:
        reports = reports.filter(
            Q(description__icontains=f_search) |
            Q(reported_by__username__icontains=f_search) |
            Q(reported_by__full_name__icontains=f_search) |
            Q(classroom__name__icontains=f_search)
        )

    reports = reports.select_related(
        'reported_by', 'classroom', 'classroom__floor',
        'classroom__floor__building', 'asset'
    ).order_by('-priority_score', '-created_at')

    ACTIVE2 = ['pending_cr', 'accepted', 'in_progress']
    tier_critical = base_qs.filter(priority_score__gte=20, status__in=ACTIVE2).count()
    tier_high     = base_qs.filter(priority_score__range=(12, 19), status__in=ACTIVE2).count()
    tier_medium   = base_qs.filter(priority_score__range=(6, 11), status__in=ACTIVE2).count()
    tier_low      = base_qs.filter(priority_score__lt=6, status__in=ACTIVE2).count()

    classroom_ids  = list(all_classrooms_qs.values_list('id', flat=True))
    total_assets   = Asset.objects.filter(classroom__in=classroom_ids, is_active=True).count()
    faulty_ids     = Report.objects.filter(
        classroom__in=classroom_ids,
        status__in=['pending_cr', 'accepted', 'in_progress'],
        asset__isnull=False,
    ).values_list('asset_id', flat=True).distinct()
    faulty_assets  = len(faulty_ids)
    healthy_assets = max(total_assets - faulty_assets, 0)

    context = {
        'user': request.user,
        'reports': reports,
        'tier_critical': tier_critical,
        'tier_high':     tier_high,
        'tier_medium':   tier_medium,
        'tier_low':      tier_low,
        'total_assets':   total_assets,
        'healthy_assets': healthy_assets,
        'faulty_assets':  faulty_assets,
    }
    return render(request, 'reports/admin_report_pdf.html', context)


# ─────────────────────────────────────────────────────────────────
# MAINTENANCE ADMIN — Transfer Classroom to Another Admin
# ─────────────────────────────────────────────────────────────────

@login_required
@require_POST
def transfer_classroom(request, classroom_id):
    """
    Superadmin or the currently assigned admin can reassign a classroom
    to a different maintenance admin (or clear the assignment).
    """
    if not (request.user.role == 'maintenance' or request.user.is_superuser):
        messages.warning(request, "Access restricted.")
        return redirect('dashboard:home')

    classroom = get_object_or_404(Classroom, id=classroom_id)

    # Non-superadmin can only transfer their own classrooms
    if not request.user.is_superuser and classroom.assigned_admin != request.user:
        messages.error(request, "You can only transfer classrooms assigned to you.")
        return redirect('dashboard:maintenance')

    new_admin_id = request.POST.get('new_admin_id', '').strip()
    if not new_admin_id:
        classroom.assigned_admin = None
        classroom.save(update_fields=['assigned_admin'])
        messages.success(request, f"{classroom.name} is now unassigned.")
        return redirect('dashboard:maintenance')

    new_admin = get_object_or_404(CustomUser, id=new_admin_id, role='maintenance')
    old_admin = classroom.assigned_admin
    classroom.assigned_admin = new_admin
    classroom.save(update_fields=['assigned_admin'])
    messages.success(
        request,
        f"✅ {classroom.name} transferred from {old_admin.username if old_admin else '—'} → {new_admin.username}."
    )
    return redirect('dashboard:maintenance')

```

---

### File: `login_backend/reports/templates/reports/classroom_map.html`

```html
{% load static %}
<!DOCTYPE html>
<html lang="en">

<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no">
    <title>{{ classroom.name }} – Report an Asset</title>

    <script src="https://cdnjs.cloudflare.com/ajax/libs/fabric.js/5.3.0/fabric.min.js"></script>
    <link rel="preconnect" href="https://fonts.googleapis.com">
    <link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap" rel="stylesheet">
    <link rel="stylesheet" href="{% static 'style.css' %}">

    <style>
        * {
            margin: 0;
            padding: 0;
            box-sizing: border-box;
            font-family: 'Inter', 'Segoe UI', sans-serif;
        }

        body {
            height: 100dvh;
            background: #233d4c;
            color: #fff;
            display: flex;
            flex-direction: column;
            overflow: hidden;
            position: relative;
        }

        body::before,
        body::after {
            content: '';
            position: fixed;
            width: 500px;
            height: 500px;
            border-radius: 50%;
            filter: blur(100px);
            z-index: 0;
            opacity: 0.30;
            pointer-events: none;
        }

        body::before {
            top: -10%;
            left: -5%;
            background: radial-gradient(circle, #3b82f6 0%, transparent 70%);
        }

        body::after {
            bottom: -10%;
            right: -5%;
            background: radial-gradient(circle, #6366f1 0%, transparent 70%);
        }

        /* Top navbar */
        .navbar {
            position: fixed;
            top: 0;
            left: 0;
            right: 0;
            z-index: 100;
            background: rgba(255, 255, 255, 0.06);
            backdrop-filter: blur(20px);
            border-bottom: 1px solid rgba(255, 255, 255, 0.10);
            padding: 8px 16px;
            display: flex;
            align-items: center;
            gap: 10px;
            flex-wrap: wrap;
        }

        .nav-back {
            background: rgba(148, 163, 184, 0.12);
            border: 1px solid rgba(148, 163, 184, 0.20);
            border-radius: 10px;
            padding: 6px 12px;
            color: #c9d1d9;
            font-size: 12px;
            text-decoration: none;
            transition: all 0.2s ease;
        }

        .nav-back:hover {
            background: rgba(148, 163, 184, 0.22);
            color: #e2e8f0;
        }

        .nav-badge {
            font-size: 12px;
            font-weight: 600;
            color: #e2e8f0;
            background: rgba(255, 255, 255, 0.06);
            border: 1px solid rgba(255, 255, 255, 0.10);
            border-radius: 8px;
            padding: 5px 12px;
        }

        .nav-info {
            margin-left: auto;
            font-size: 11px;
            color: #b0bec5;
            background: rgba(59, 130, 246, 0.08);
            border: 1px solid rgba(59, 130, 246, 0.16);
            border-radius: 8px;
            padding: 4px 10px;
        }

        .btn-other {
            background: #ffffff;
            color: #0f172a;
            border: none;
            border-radius: 10px;
            padding: 7px 16px;
            font-size: 13px;
            font-weight: 700;
            cursor: pointer;
            margin-left: auto;
            transition: all 0.2s ease;
        }

        .btn-other:hover {
            background: #f1f5f9;
            box-shadow: 0 0 18px rgba(255, 255, 255, 0.20);
        }

        /* Canvas area */
        .main {
            flex: 1;
            padding: 52px 4px 0;
            display: flex;
            align-items: center;
            justify-content: center;
            overflow: hidden;
            position: relative;
            z-index: 1;
        }

        .canvas-wrap {
            width: 100%;
            height: 100%;
            border: 1px solid rgba(255, 255, 255, 0.12);
            border-radius: 14px;
            background: rgba(255, 255, 255, 0.04);
            backdrop-filter: blur(6px);
            overflow: hidden;
            display: flex;
            align-items: center;
            justify-content: center;
            box-shadow: 0 8px 32px rgba(0, 0, 0, 0.5);
            touch-action: none;
        }

        canvas {
            max-width: 100%;
            max-height: 100%;
            border-radius: 10px;
        }

        /* Legend bar at very bottom */
        .legend {
            position: fixed;
            bottom: 0;
            left: 0;
            right: 0;
            z-index: 100;
            background: rgba(255, 255, 255, 0.06);
            backdrop-filter: blur(20px);
            border-top: 1px solid rgba(255, 255, 255, 0.10);
            padding: 8px 16px;
            display: flex;
            align-items: center;
            gap: 16px;
            flex-wrap: wrap;
            font-size: 12px;
            color: #c9d1d9;
        }

        .legend-dot {
            display: inline-block;
            width: 12px;
            height: 12px;
            border-radius: 3px;
            margin-right: 4px;
        }

        /* Tooltip */
        #assetTooltip {
            position: fixed;
            z-index: 200;
            background: rgba(15, 23, 42, 0.92);
            border: 1px solid rgba(255, 255, 255, 0.12);
            border-radius: 10px;
            padding: 10px 14px;
            font-size: 12px;
            color: #e2e8f0;
            pointer-events: none;
            display: none;
            max-width: 220px;
            box-shadow: 0 8px 24px rgba(0, 0, 0, 0.5);
        }

        @media(max-width:600px) {
            .navbar {
                padding: 7px 10px;
                gap: 6px;
            }

            .main {
                padding: 48px 2px 0;
            }
        }
    </style>
</head>

<body>

    <div class="navbar">
        <a href="{% url 'reports:select_classroom' %}" class="nav-back">← Classrooms</a>
        <span class="nav-badge">🚪 {{ classroom.name }} — {{ classroom.floor.building.name }}</span>
        <span class="nav-info">👆 Click an asset to report it</span>
        <button class="btn-other" onclick="openOtherReport()">+ Report Other Issue</button>
    </div>

    <div class="main">
        <div class="canvas-wrap" id="wrapper">
            <canvas id="classCanvas"></canvas>
        </div>
    </div>

    <div class="legend">
        <span><span class="legend-dot" style="background:#93c5fd;"></span> Clickable Asset</span>
        <span><span class="legend-dot" style="background:#f87171;border:2px solid #ef4444;"></span> Already Reported
            (active)</span>
        <span>Click an asset to open the report form</span>
    </div>

    <div id="assetTooltip"></div>

    <script>
        const ASSETS = {{ assets_json|safe }};
        const SUBMIT_BASE = "{{ report_submit_base_url }}";
        const BASE_W = 794, BASE_H = 1123;

        const canvas = new fabric.Canvas('classCanvas', {
            preserveObjectStacking: true,
            selection: false,
            allowTouchScrolling: false,
        });
        canvas.backgroundColor = '#ffffff';

        fabric.Object.prototype.cornerSize = 0;
        fabric.Object.prototype.hasControls = false;
        fabric.Object.prototype.hasBorders = false;
        fabric.Object.prototype.lockMovementX = true;
        fabric.Object.prototype.lockMovementY = true;

        let fitScale = 1;

        function fitToScreen() {
            const wrap = document.getElementById('wrapper');
            const w = wrap.clientWidth, h = wrap.clientHeight;
            fitScale = Math.max(Math.min(w / BASE_W, h / BASE_H), 0.30);
            canvas.setDimensions({ width: BASE_W * fitScale, height: BASE_H * fitScale });
            canvas.setZoom(fitScale);
            canvas.renderAll();
        }

        window.addEventListener('resize', fitToScreen);
        setTimeout(fitToScreen, 80);

        // ── Color per asset type
        const COLOR_MAP = {
            fan: '#bfdbfe', light: '#fef08a', board: '#bbf7d0', projector: '#fed7aa',
            clock: '#fbcfe8', switch: '#d6d3d1', door: '#c4b5a5', window: '#bae6fd',
            ac: '#99f6e4', other: '#e9d5ff', default: '#e2e8f0'
        };

        function colorFor(type) { return COLOR_MAP[type] || COLOR_MAP.default; }

        // ── Tooltip
        const tooltip = document.getElementById('assetTooltip');
        function showTip(x, y, html) {
            tooltip.innerHTML = html;
            tooltip.style.left = (x + 12) + 'px';
            tooltip.style.top = (y + 12) + 'px';
            tooltip.style.display = 'block';
        }
        function hideTip() { tooltip.style.display = 'none'; }

        // ── Build canvas objects from backend asset data
        ASSETS.forEach(asset => {
            const isReported = asset.has_active_report;

            const fillColor = isReported ? 'rgba(239,68,68,0.15)' : colorFor(asset.asset_type);
            const strokeColor = isReported ? '#ef4444' : '#1e293b';
            const strokeW = isReported ? 2.5 : 1.5;

            const rect = new fabric.Rect({
                width: asset.width, height: asset.height,
                fill: fillColor, stroke: strokeColor, strokeWidth: strokeW,
                originX: 'center', originY: 'center', rx: 4, ry: 4,
            });

            const label = new fabric.Text(asset.label, {
                fontSize: Math.min(14, asset.width / 5),
                fontWeight: '600', fontFamily: 'Inter, sans-serif',
                originX: 'center', originY: 'center', fill: '#0f172a',
            });

            const group = new fabric.Group([rect, label], {
                left: asset.position_x,
                top: asset.position_y,
                angle: asset.rotation || 0,
                selectable: !isReported,
                hoverCursor: isReported ? 'not-allowed' : 'pointer',
                assetId: asset.id,
                assetLabel: asset.label,
                isReported: isReported,
                identifier: asset.identifier,
            });

            // Tooltip on hover
            group.on('mouseover', function (e) {
                const pt = e.pointer;
                if (!pt) return;
                const msg = isReported
                    ? `<strong>${asset.label}</strong><br><span style="color:#f87171">⚠️ Active report exists</span>`
                    : `<strong>${asset.label}</strong><br><span style="color:#4ade80">✔ Click to report</span><br><small style="color:#b0bec5">${asset.identifier}</small>`;
                showTip(pt.x * fitScale, pt.y * fitScale, msg);
            });
            group.on('mouseout', hideTip);

            if (!isReported) {
                group.on('mousedown', function () {
                    window.location.href = SUBMIT_BASE + asset.id + '/';
                });
            }

            canvas.add(group);
        });

        canvas.renderAll();

        function openOtherReport() {
            window.location.href = SUBMIT_BASE;  // no asset_id → Other type
        }
    </script>
</body>

</html>
```

---

### File: `login_backend/reports/templates/reports/select_classroom.html`

```html
{% extends 'base_dashboard.html' %}
{% block title %}Select Classroom — ClassMap{% endblock %}
{% block extra_head %}
<style>
  .card {
    max-width: 900px !important;
  }

  .filter-row {
    display: flex;
    gap: 12px;
    flex-wrap: wrap;
    margin-bottom: 20px;
    align-items: flex-end;
  }

  .filter-group {
    display: flex;
    flex-direction: column;
    gap: 5px;
    flex: 1;
    min-width: 180px;
  }

  .filter-label {
    font-size: 11px;
    text-transform: uppercase;
    letter-spacing: .06em;
    color: #aab4c0;
    font-weight: 700;
  }

  .themed-select {
    background: rgba(15, 23, 42, .7);
    border: 1px solid rgba(148, 163, 184, .22);
    border-radius: 10px;
    color: #e2e8f0;
    padding: 10px 14px;
    font-size: 13px;
    font-family: inherit;
    outline: none;
    width: 100%;
    cursor: pointer;
  }

  .themed-select:focus {
    border-color: rgba(99, 102, 241, .5);
  }

  .classroom-grid {
    display: flex;
    flex-wrap: wrap;
    gap: 10px;
    margin-top: 6px;
  }

  .classroom-btn {
    display: inline-flex;
    align-items: center;
    gap: 8px;
    background: rgba(59, 130, 246, .10);
    border: 1px solid rgba(59, 130, 246, .20);
    border-radius: 12px;
    padding: 10px 16px;
    color: #93c5fd;
    font-size: 13px;
    font-weight: 500;
    cursor: pointer;
    text-decoration: none;
    transition: all .2s;
  }

  .classroom-btn:hover {
    background: rgba(59, 130, 246, .22);
    border-color: rgba(59, 130, 246, .40);
    color: #bfdbfe;
    transform: translateY(-1px);
    box-shadow: 0 4px 16px rgba(59, 130, 246, .20);
  }

  .classroom-btn.exam-hall {
    background: rgba(251, 191, 36, .10);
    border-color: rgba(251, 191, 36, .22);
    color: #fbbf24;
  }

  .classroom-btn.exam-hall:hover {
    background: rgba(251, 191, 36, .22);
  }

  .exam-badge {
    font-size: 10px;
    background: rgba(251, 191, 36, .20);
    border-radius: 4px;
    padding: 1px 5px;
  }

  .section-label {
    font-size: 11px;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: .07em;
    color: #6366f1;
    margin-bottom: 10px;
    padding-bottom: 8px;
    border-bottom: 1px solid rgba(255, 255, 255, .07);
  }

  #classroomResults {
    min-height: 60px;
  }

  .hint {
    font-size: 12px;
    color: #aab4c0;
    font-style: italic;
    padding: 20px 0;
  }
</style>
{% endblock %}

{% block profile_details %}{% endblock %}

{% block extra_content %}
<div class="dashboard-details">
  <h1>Select Classroom to Report</h1>
</div>
<p style="font-size:13px;color:#b0bec5;margin-bottom:22px;">
  Filter by building and floor, then click a classroom to open its asset map.
  ⭐ Yellow = exam hall (higher priority).
</p>

{% if buildings %}
{# ── Cascading filter ── #}
<div class="filter-row">
  <div class="filter-group">
    <label class="filter-label">Building</label>
    <select class="themed-select" id="bldSelect" onchange="updateFloors()">
      <option value="">— All Buildings —</option>
      {% for bname, bdata in buildings.items %}
      <option value="{{ bname }}">{{ bname }}</option>
      {% endfor %}
    </select>
  </div>
  <div class="filter-group">
    <label class="filter-label">Floor</label>
    <select class="themed-select" id="flrSelect" onchange="updateClassrooms()">
      <option value="">— All Floors —</option>
    </select>
  </div>
</div>

<div id="classroomResults">
  <p class="hint">Select a building to filter classrooms.</p>
</div>

<script>
  // DATA: { "BUILDING NAME": { "FLOOR": [ {id, name, exam}, ... ], ... }, ... }
  var DATA = {
    {% for bname, bdata in buildings.items %}"{{ bname }}": {
      {% for fname, rooms in bdata.floors.items %}"{{ fname }}": [
        {% for c in rooms %}{"id": {{ c.id }}, "name": "{{ c.name }}", "exam": {{ c.is_exam_hall|yesno:"true,false" }}}{% if not forloop.last %},{% endif %}
        {% endfor %}
      ]{% if not forloop.last %},{% endif %}
      {% endfor %}
    }{% if not forloop.last %},{% endif %}
    {% endfor %}
  };

  var MAP_BASE = "{% url 'reports:classroom_map' 0 %}".replace('/0/map/', '/');

  function updateFloors() {
    var bld = document.getElementById('bldSelect').value;
    var flrSel = document.getElementById('flrSelect');
    flrSel.innerHTML = '<option value="">— All Floors —</option>';
    if (bld && DATA[bld]) {
      Object.keys(DATA[bld]).forEach(function (f) {
        var opt = document.createElement('option');
        opt.value = f; opt.textContent = 'Floor: ' + f;
        flrSel.appendChild(opt);
      });
    }
    updateClassrooms();
  }

  function updateClassrooms() {
    var bld = document.getElementById('bldSelect').value;
    var flr = document.getElementById('flrSelect').value;
    var out = document.getElementById('classroomResults');

    if (!bld) { out.innerHTML = '<p class="hint">Select a building to filter classrooms.</p>'; return; }

    var html = '';
    var floors = DATA[bld];
    var floorKeys = flr ? [flr] : Object.keys(floors);

    floorKeys.forEach(function (fname) {
      if (!floors[fname]) return;
      html += '<div style="margin-bottom:18px;">';
      html += '<div class="section-label">Floor: ' + fname + '</div>';
      html += '<div class="classroom-grid">';
      floors[fname].forEach(function (c) {
        var cls = 'classroom-btn' + (c.exam ? ' exam-hall' : '');
        html += '<a href="' + MAP_BASE + c.id + '/map/" class="' + cls + '">';
        html += '🚪 ' + c.name;
        if (c.exam) html += ' <span class="exam-badge">EXAM</span>';
        html += '</a>';
      });
      html += '</div></div>';
    });
    out.innerHTML = html || '<p class="hint">No classrooms on this floor.</p>';
  }
</script>
{% else %}
<p class="hint">No classrooms have been set up yet. Contact the Maintenance Admin.</p>
{% endif %}
{% endblock %}
```

---

### File: `login_backend/reports/templates/reports/edit_report.html`

```html
{% extends 'base_dashboard.html' %}
{% block title %}Edit Report #{{ report.id }}{% endblock %}

{% block extra_head %}
<style>
    .card { max-width: 680px !important; }

    .form-section-label {
        font-size: 10px; text-transform: uppercase; letter-spacing: .09em;
        color: #6366f1; font-weight: 700; margin: 22px 0 10px;
    }
    .form-section-label:first-child { margin-top: 0; }

    .form-group { margin-bottom: 18px; }
    .form-group label {
        display: block; font-size: 11px; text-transform: uppercase;
        letter-spacing: .06em; color: #aab4c0; font-weight: 600; margin-bottom: 6px;
    }
    .form-group .help { font-size: 11px; color: #6b7a8d; margin-top: 4px; }
    .form-group .error { font-size: 11px; color: #f87171; margin-top: 4px; }

    /* Themed inputs — reuse the same palette as submit_report */
    .themed-input {
        width: 100%; background: rgba(15,23,42,.7);
        border: 1px solid rgba(148,163,184,.22); border-radius: 10px;
        color: #e2e8f0; padding: 10px 14px; font-size: 13px;
        font-family: inherit; outline: none; resize: vertical;
        transition: border-color .2s; box-sizing: border-box;
    }
    .themed-input:focus { border-color: rgba(99,102,241,.55); }

    .themed-select {
        width: 100%; background: rgba(15,23,42,.7);
        border: 1px solid rgba(148,163,184,.22); border-radius: 10px;
        color: #e2e8f0; padding: 9px 14px; font-size: 13px;
        font-family: inherit; outline: none; appearance: none;
        transition: border-color .2s; box-sizing: border-box;
    }
    .themed-select:focus { border-color: rgba(99,102,241,.55); }

    .themed-file {
        color: #b0bec5; font-size: 13px;
    }

    /* Criticality selector pills */
    .crit-row { display: flex; gap: 10px; flex-wrap: wrap; }
    .crit-pill {
        flex: 1; min-width: 100px; position: relative;
        border-radius: 12px; cursor: pointer;
    }
    .crit-pill input { position: absolute; opacity: 0; width: 0; height: 0; }
    .crit-pill-inner {
        display: flex; flex-direction: column; align-items: center;
        gap: 6px; padding: 12px 10px; border-radius: 12px;
        border: 1px solid rgba(255,255,255,.10);
        background: rgba(255,255,255,.03);
        transition: all .2s; font-size: 12px; font-weight: 600;
        color: #aab4c0; text-align: center;
    }
    .crit-pill input:checked + .crit-pill-inner {
        border-color: currentColor; background: rgba(255,255,255,.07);
    }
    .crit-low  .crit-pill-inner { color: #94a3b8; }
    .crit-med  .crit-pill-inner { color: #fbbf24; }
    .crit-high .crit-pill-inner { color: #f87171; }

    /* Existing photo preview */
    .photo-preview {
        width: 110px; height: 90px; object-fit: cover;
        border-radius: 10px; border: 1px solid rgba(255,255,255,.10);
        margin-bottom: 8px;
    }
    .clear-photo-row {
        display: flex; align-items: center; gap: 8px;
        font-size: 12px; color: #b0bec5; margin-top: 6px;
    }
    .clear-photo-row input[type=checkbox] { accent-color: #f87171; width: 15px; height: 15px; }

    /* Locked info box */
    .locked-info {
        background: rgba(255,255,255,.03); border: 1px solid rgba(255,255,255,.07);
        border-radius: 12px; padding: 12px 16px; font-size: 13px;
        color: #c9d1d9; margin-bottom: 4px;
    }
    .locked-info .lock-label {
        font-size: 10px; text-transform: uppercase; letter-spacing: .06em;
        color: #6b7a8d; font-weight: 600; margin-bottom: 4px;
    }

    /* Action buttons */
    .form-actions { display: flex; gap: 12px; margin-top: 28px; flex-wrap: wrap; }
    .btn-save {
        background: #6366f1; border: none; border-radius: 11px; color: #fff;
        padding: 11px 26px; font-size: 13px; font-weight: 700;
        cursor: pointer; font-family: inherit; transition: background .2s;
    }
    .btn-save:hover { background: #4f46e5; }
    .btn-cancel {
        background: rgba(255,255,255,.06); border: 1px solid rgba(255,255,255,.12);
        border-radius: 11px; color: #b0bec5; padding: 11px 22px;
        font-size: 13px; font-weight: 600; text-decoration: none;
        font-family: inherit; transition: background .2s;
    }
    .btn-cancel:hover { background: rgba(255,255,255,.12); }
</style>
{% endblock %}

{% block profile_details %}{% endblock %}

{% block extra_content %}
<div class="dashboard-details"><h1>Edit Report #{{ report.id }}</h1></div>

{% if messages %}
{% for msg in messages %}
<div style="margin-bottom:14px;padding:10px 16px;border-radius:10px;font-size:13px;
    background:{% if msg.tags == 'error' %}rgba(239,68,68,.14){% else %}rgba(74,222,128,.10){% endif %};
    border:1px solid {% if msg.tags == 'error' %}rgba(239,68,68,.30){% else %}rgba(74,222,128,.22){% endif %};
    color:{% if msg.tags == 'error' %}#f87171{% else %}#4ade80{% endif %};">
    {{ msg }}
</div>
{% endfor %}
{% endif %}

<form method="post" enctype="multipart/form-data">
{% csrf_token %}

{# ── Locked info (read-only) ── #}
<div class="form-section-label">📍 Report Location (locked)</div>
<div class="locked-info">
    <div class="lock-label">Classroom</div>
    <div>{{ report.classroom.name }} — {{ report.classroom.floor.building.name }}</div>
</div>
{% if report.asset %}
<div class="locked-info" style="margin-top:8px;">
    <div class="lock-label">Asset</div>
    <div>🔧 {{ report.asset.get_asset_type_display }} ({{ report.asset.identifier }})</div>
</div>
{% endif %}

{# ── Criticality ── #}
<div class="form-section-label" style="margin-top:22px;">⚡ Severity</div>
<div class="form-group">
    <div class="crit-row">
        <label class="crit-pill crit-low">
            <input type="radio" name="criticality" value="low"
                {% if selected_criticality == 'low' %}checked{% endif %}>
            <div class="crit-pill-inner">⬇️<br>Low</div>
        </label>
        <label class="crit-pill crit-med">
            <input type="radio" name="criticality" value="medium"
                {% if selected_criticality == 'medium' %}checked{% endif %}>
            <div class="crit-pill-inner">⚡<br>Medium</div>
        </label>
        <label class="crit-pill crit-high">
            <input type="radio" name="criticality" value="high"
                {% if selected_criticality == 'high' %}checked{% endif %}>
            <div class="crit-pill-inner">🔴<br>High</div>
        </label>
    </div>
    {% if form.criticality.errors %}<div class="error">{{ form.criticality.errors.0 }}</div>{% endif %}
</div>

{# ── Description ── #}
<div class="form-section-label">📝 Description</div>
<div class="form-group">
    <textarea name="description" class="themed-input" rows="5"
        placeholder="Describe the issue clearly...">{{ form.description.value }}</textarea>
    {% if form.description.errors %}<div class="error">{{ form.description.errors.0 }}</div>{% endif %}
</div>

{# ── Photo ── #}
<div class="form-section-label">📷 Evidence Photo</div>
<div class="form-group">
    {% if report.photo %}
    <div>
        <div style="font-size:11px;color:#aab4c0;margin-bottom:6px;">Current photo:</div>
        <img src="{{ report.photo.url }}" class="photo-preview" alt="Current photo">
    </div>
    <label class="clear-photo-row">
        <input type="checkbox" name="clear_photo" {% if form.clear_photo.value %}checked{% endif %}>
        Remove existing photo
    </label>
    <div style="font-size:11px;color:#6b7a8d;margin:8px 0 4px;">Or upload a new photo to replace it:</div>
    {% else %}
    <div style="font-size:11px;color:#aab4c0;margin-bottom:8px;">No photo currently attached.</div>
    {% endif %}
    <input type="file" name="photo" class="themed-file" accept="image/*">
    {% if form.photo.errors %}<div class="error">{{ form.photo.errors.0 }}</div>{% endif %}
    <div class="help">Leave blank to keep the existing photo (if any).</div>
</div>

{# ── Actions ── #}
<div class="form-actions">
    <button type="submit" class="btn-save">💾 Save Changes</button>
    <a href="{% url 'reports:my_reports' %}" class="btn-cancel">✕ Cancel</a>
</div>

</form>
{% endblock %}

```

---

### File: `login_backend/reports/templates/reports/submit_report.html`

```html
{% extends 'base_dashboard.html' %}
{% block title %}Submit Report{% endblock %}
{% block extra_head %}
<style>
    .card {
        max-width: 700px !important
    }

    .report-context {
        background: rgba(59, 130, 246, .08);
        border: 1px solid rgba(59, 130, 246, .18);
        border-radius: 14px;
        padding: 16px 20px;
        margin-bottom: 24px
    }

    .ctx-row {
        display: flex;
        gap: 8px;
        align-items: center;
        font-size: 13px;
        color: #93c5fd;
        margin-bottom: 4px
    }

    .ctx-row:last-child {
        margin-bottom: 0
    }

    .ctx-label {
        color: #aab4c0;
        font-size: 11px;
        text-transform: uppercase;
        letter-spacing: .06em;
        font-weight: 600;
        width: 80px;
        flex-shrink: 0
    }

    .asset-chip {
        display: inline-flex;
        align-items: center;
        gap: 6px;
        background: rgba(74, 222, 128, .10);
        border: 1px solid rgba(74, 222, 128, .22);
        border-radius: 20px;
        padding: 3px 12px;
        font-size: 12px;
        color: #4ade80;
        font-weight: 600
    }

    .other-chip {
        display: inline-flex;
        align-items: center;
        gap: 6px;
        background: rgba(251, 191, 36, .10);
        border: 1px solid rgba(251, 191, 36, .22);
        border-radius: 20px;
        padding: 3px 12px;
        font-size: 12px;
        color: #fbbf24;
        font-weight: 600
    }

    .form-section {
        margin-bottom: 18px
    }

    .form-label {
        display: block;
        font-size: 12px;
        font-weight: 600;
        text-transform: uppercase;
        letter-spacing: .06em;
        color: #b0bec5;
        margin-bottom: 8px
    }

    .themed-input {
        width: 100%;
        background: rgba(15, 23, 42, .65);
        border: 1px solid rgba(148, 163, 184, .28);
        border-radius: 11px;
        color: #e2e8f0;
        padding: 11px 14px;
        font-size: 14px;
        font-family: inherit;
        outline: none;
        transition: border-color .2s, box-shadow .2s;
        box-sizing: border-box
    }

    .themed-input::placeholder {
        color: #aab4c0
    }

    .themed-input:focus {
        border-color: rgba(255, 255, 255, .35);
        box-shadow: 0 0 0 3px rgba(255, 255, 255, .05)
    }

    .criticality-group {
        display: flex;
        gap: 10px;
        flex-wrap: wrap;
        margin-top: 6px
    }

    .crit-label {
        display: flex;
        align-items: center;
        gap: 8px;
        background: rgba(255, 255, 255, .05);
        border: 1px solid rgba(255, 255, 255, .10);
        border-radius: 10px;
        padding: 10px 16px;
        cursor: pointer;
        font-size: 13px;
        color: #e2e8f0;
        transition: all .2s ease;
        flex: 1;
        min-width: 100px
    }

    .crit-label input[type=radio] {
        accent-color: #3b82f6;
        width: 15px;
        height: 15px
    }

    .crit-label:has(input:checked) {
        background: rgba(255, 255, 255, .12);
        border-color: rgba(255, 255, 255, .25);
        color: #fff
    }

    .file-upload-area {
        background: rgba(255, 255, 255, .03);
        border: 1px dashed rgba(255, 255, 255, .15);
        border-radius: 12px;
        padding: 20px;
        text-align: center;
        cursor: pointer;
        transition: border-color .2s;
        font-size: 13px;
        color: #aab4c0;
        display: block
    }

    .file-upload-area:hover {
        border-color: rgba(255, 255, 255, .30);
        color: #c9d1d9
    }

    .submit-btn {
        width: 100%;
        background: #fff;
        color: #0f172a;
        border: none;
        border-radius: 14px;
        padding: 14px 20px;
        font-size: 15px;
        font-weight: 700;
        cursor: pointer;
        transition: all .2s ease;
        margin-top: 8px;
        font-family: inherit
    }

    .submit-btn:hover {
        background: #f1f5f9;
        transform: scale(1.01);
        box-shadow: 0 0 24px rgba(255, 255, 255, .20)
    }

    .cancel-link {
        display: block;
        text-align: center;
        margin-top: 12px;
        font-size: 13px;
        color: #aab4c0;
        text-decoration: none;
        transition: color .2s
    }

    .cancel-link:hover {
        color: #c9d1d9
    }

    .errorlist {
        margin-top: 6px
    }

    .error-msg {
        color: #f87171;
        font-size: 12px;
        display: block
    }
</style>
{% endblock %}

{% block extra_content %}
<div class="dashboard-details">
    <h1>Submit a Report</h1>
</div>

<div class="report-context">
    <div class="ctx-row">
        <span class="ctx-label">Classroom</span>
        <span>🚪 {{ classroom.name }} &mdash; {{ classroom.floor.building.name }}, {{ classroom.floor.number }}</span>
    </div>
    <div class="ctx-row">
        <span class="ctx-label">Asset</span>
        {% if asset %}
        <span class="asset-chip">✔ {{ asset.get_asset_type_display }} ({{ asset.identifier }})</span>
        {% else %}
        <span class="other-chip">⚠ Other / General Issue</span>
        {% endif %}
    </div>
    <div class="ctx-row">
        <span class="ctx-label">Type</span>
        <span>{{ issue_type|title }}</span>
    </div>
</div>

<form method="POST" enctype="multipart/form-data">
    {% csrf_token %}

    {% if form.non_field_errors %}
    <div class="errorlist" style="margin-bottom:16px;">
        {% for error in form.non_field_errors %}
        <span class="error-msg">{{ error }}</span>
        {% endfor %}
    </div>
    {% endif %}

    <div class="form-section">
        <label class="form-label" for="id_description">Description</label>
        <textarea class="themed-input" id="id_description" name="description" rows="4"
            placeholder="Describe the issue clearly...">{{ form.description.value|default_if_none:'' }}</textarea>
        {% if form.description.errors %}
        <div class="errorlist">{% for e in form.description.errors %}<span class="error-msg">{{ e }}</span>{% endfor %}
        </div>
        {% endif %}
    </div>

    <div class="form-section">
        <label class="form-label">How severe is this issue?</label>
        <div class="criticality-group">

            <label class="crit-label">
                {% if selected_criticality == "low" %}
                <input type="radio" name="criticality" value="low" checked>
                {% else %}
                <input type="radio" name="criticality" value="low">
                {% endif %}
                🟢 Low
            </label>

            <label class="crit-label">
                {% if selected_criticality == "medium" %}
                <input type="radio" name="criticality" value="medium" checked>
                {% else %}
                <input type="radio" name="criticality" value="medium">
                {% endif %}
                🟡 Medium
            </label>

            <label class="crit-label">
                {% if selected_criticality == "high" %}
                <input type="radio" name="criticality" value="high" checked>
                {% else %}
                <input type="radio" name="criticality" value="high">
                {% endif %}
                🔴 High
            </label>

        </div>
    </div>

    <div class="form-section">
        <label class="form-label">
            Evidence Photo
            <span style="color:#aab4c0;font-weight:400;text-transform:none;">(optional — adds +1 to priority)</span>
        </label>
        <label class="file-upload-area" for="id_photo">
            📷 Click to upload a photo of the issue
            <input type="file" id="id_photo" name="photo" accept="image/*" hidden>
        </label>
        <div id="photoPreview" style="margin-top:10px;display:none;">
            <img id="previewImg" style="max-width:100%;border-radius:10px;border:1px solid rgba(255,255,255,.12);"
                alt="Preview">
        </div>
    </div>

    <button type="submit" class="submit-btn">Submit Report</button>
    <a href="{% url 'reports:classroom_map' classroom.id %}" class="cancel-link">← Cancel, go back to map</a>
</form>

<script>
    document.getElementById('id_photo').addEventListener('change', function () {
        var file = this.files[0];
        if (!file) return;
        var reader = new FileReader();
        reader.onload = function (e) {
            document.getElementById('previewImg').src = e.target.result;
            document.getElementById('photoPreview').style.display = 'block';
        };
        reader.readAsDataURL(file);
    });
</script>
{% endblock %}
```

---

### File: `login_backend/reports/templates/reports/admin_reports.html`

```html
{% extends 'base_dashboard.html' %}
{% block title %}Priority Reports Dashboard{% endblock %}

{% block extra_head %}
<script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.0/dist/chart.umd.min.js"></script>
<style>
    .card {
        max-width: 1150px !important
    }

    /* ── Dashboard header row ── */
    .dash-header {
        display: flex;
        gap: 16px;
        flex-wrap: wrap;
        margin-bottom: 22px
    }

    /* ── Chart panels ── */
    .chart-panel {
        background: rgba(255, 255, 255, .04);
        border: 1px solid rgba(255, 255, 255, .09);
        border-radius: 16px;
        padding: 18px;
        flex: 1;
        min-width: 220px
    }

    .chart-title {
        font-size: 11px;
        text-transform: uppercase;
        letter-spacing: .07em;
        color: #6366f1;
        font-weight: 700;
        margin-bottom: 14px
    }

    .chart-wrap {
        position: relative;
        height: 160px
    }

    /* ── Asset health ── */
    .health-panel {
        background: rgba(255, 255, 255, .04);
        border: 1px solid rgba(255, 255, 255, .09);
        border-radius: 16px;
        padding: 18px;
        min-width: 200px
    }

    .health-row {
        display: flex;
        align-items: center;
        gap: 10px;
        margin-bottom: 10px
    }

    .health-bar-bg {
        flex: 1;
        height: 10px;
        background: rgba(255, 255, 255, .06);
        border-radius: 99px;
        overflow: hidden
    }

    .health-bar-fill {
        height: 100%;
        border-radius: 99px;
        transition: width .6s ease
    }

    .health-stat {
        font-size: 12px;
        color: #c9d1d9;
        white-space: nowrap
    }

    /* ── Filter bar ── */
    .filter-bar {
        background: rgba(255, 255, 255, .04);
        border: 1px solid rgba(255, 255, 255, .09);
        border-radius: 14px;
        padding: 14px 16px;
        margin-bottom: 20px;
        display: flex;
        gap: 10px;
        flex-wrap: wrap;
        align-items: flex-end
    }

    .filter-bar select,
    .filter-bar input {
        background: rgba(15, 23, 42, .7);
        border: 1px solid rgba(148, 163, 184, .22);
        border-radius: 9px;
        color: #e2e8f0;
        padding: 7px 11px;
        font-size: 12px;
        font-family: inherit;
        outline: none
    }

    .filter-bar input {
        flex: 1;
        min-width: 160px
    }

    .filter-bar button {
        background: rgba(99, 102, 241, .18);
        border: 1px solid rgba(99, 102, 241, .35);
        border-radius: 9px;
        color: #a5b4fc;
        padding: 7px 18px;
        font-size: 12px;
        cursor: pointer;
        font-family: inherit;
        font-weight: 600
    }

    .filter-bar button:hover {
        background: rgba(99, 102, 241, .30)
    }

    /* ── Report rows ── */
    .report-row {
        background: rgba(255, 255, 255, .04);
        border: 1px solid rgba(255, 255, 255, .08);
        border-radius: 14px;
        padding: 14px 16px;
        margin-bottom: 10px;
        display: grid;
        grid-template-columns: auto 1fr;
        gap: 12px;
        align-items: start;
        transition: border-color .2s
    }

    .report-row:hover {
        border-color: rgba(255, 255, 255, .14)
    }

    .score-badge {
        width: 50px;
        height: 50px;
        border-radius: 12px;
        display: flex;
        align-items: center;
        justify-content: center;
        font-size: 15px;
        font-weight: 800;
        flex-shrink: 0
    }

    .score-crit {
        background: rgba(239, 68, 68, .18);
        border: 1px solid rgba(239, 68, 68, .35);
        color: #f87171
    }

    .score-high {
        background: rgba(251, 191, 36, .14);
        border: 1px solid rgba(251, 191, 36, .30);
        color: #fbbf24
    }

    .score-med {
        background: rgba(99, 102, 241, .14);
        border: 1px solid rgba(99, 102, 241, .30);
        color: #a5b4fc
    }

    .score-low {
        background: rgba(148, 163, 184, .12);
        border: 1px solid rgba(148, 163, 184, .25);
        color: #c9d1d9
    }

    .ri-inner {
        display: flex;
        gap: 14px;
        justify-content: space-between;
        align-items: flex-start
    }

    .ri-content {
        flex: 1;
        min-width: 0
    }

    .ri-title {
        font-size: 14px;
        font-weight: 600;
        color: #f1f5f9;
        margin-bottom: 4px
    }

    .ri-meta {
        font-size: 12px;
        color: #b0bec5;
        display: flex;
        gap: 8px;
        flex-wrap: wrap;
        margin-bottom: 6px
    }

    .ri-desc {
        font-size: 12px;
        color: #c9d1d9;
        margin-bottom: 10px;
        line-height: 1.5
    }

    .ri-photo-thumb {
        width: 72px;
        height: 72px;
        object-fit: cover;
        border-radius: 10px;
        border: 1px solid rgba(255, 255, 255, .10);
        cursor: pointer;
        flex-shrink: 0;
        transition: transform .2s, border-color .2s
    }

    .ri-photo-thumb:hover {
        transform: scale(1.06);
        border-color: rgba(99, 102, 241, .5)
    }

    .status-row {
        display: flex;
        gap: 8px;
        flex-wrap: wrap;
        align-items: center
    }

    .status-form {
        display: inline-flex;
        gap: 6px;
        align-items: center
    }

    .status-form select {
        background: rgba(15, 23, 42, .7);
        border: 1px solid rgba(148, 163, 184, .18);
        border-radius: 8px;
        color: #e2e8f0;
        padding: 4px 9px;
        font-size: 11px;
        font-family: inherit;
        outline: none
    }

    .update-btn {
        background: rgba(255, 255, 255, .10);
        border: 1px solid rgba(255, 255, 255, .14);
        border-radius: 8px;
        color: #e2e8f0;
        padding: 4px 14px;
        font-size: 11px;
        cursor: pointer;
        font-family: inherit
    }

    .update-btn:hover {
        background: rgba(255, 255, 255, .20)
    }

    /* Badges */
    .badge {
        display: inline-block;
        border-radius: 20px;
        padding: 2px 9px;
        font-size: 11px;
        font-weight: 700;
        white-space: nowrap
    }

    .b-pending {
        background: rgba(251, 191, 36, .12);
        color: #fbbf24;
        border: 1px solid rgba(251, 191, 36, .25)
    }

    .b-accepted {
        background: rgba(74, 222, 128, .10);
        color: #4ade80;
        border: 1px solid rgba(74, 222, 128, .22)
    }

    .b-declined {
        background: rgba(248, 113, 113, .10);
        color: #f87171;
        border: 1px solid rgba(248, 113, 113, .22)
    }

    .b-inprog {
        background: rgba(59, 130, 246, .12);
        color: #60a5fa;
        border: 1px solid rgba(59, 130, 246, .25)
    }

    .b-resolved {
        background: rgba(99, 102, 241, .12);
        color: #a5b4fc;
        border: 1px solid rgba(99, 102, 241, .25)
    }

    .b-rejected {
        background: rgba(148, 163, 184, .10);
        color: #c9d1d9;
        border: 1px solid rgba(148, 163, 184, .20)
    }

    .b-high {
        background: rgba(239, 68, 68, .12);
        color: #f87171;
        border: 1px solid rgba(239, 68, 68, .22)
    }

    .b-medium {
        background: rgba(251, 191, 36, .10);
        color: #fbbf24;
        border: 1px solid rgba(251, 191, 36, .20)
    }

    .b-low {
        background: rgba(148, 163, 184, .10);
        color: #c9d1d9;
        border: 1px solid rgba(148, 163, 184, .20)
    }

    .empty {
        color: #aab4c0;
        font-size: 13px;
        font-style: italic;
        padding: 24px 0;
        text-align: center
    }

    /* ────────────────────────────────────────────────────── */
    /* ── SLIDE-OUT DETAIL DRAWER ── */
    /* Note: drawer HTML is rendered OUTSIDE .card in extra_scripts */
    /* to escape backdrop-filter stacking context. */
    /* ────────────────────────────────────────────────────── */
    .drawer-overlay {
        display: none;
        position: fixed;
        inset: 0;
        background: rgba(0, 0, 0, .60);
        z-index: 99000;
        backdrop-filter: blur(3px);
        -webkit-backdrop-filter: blur(3px);
    }

    .drawer-overlay.open {
        display: block;
    }

    .detail-drawer {
        position: fixed;
        top: 0;
        right: 0;
        bottom: 0;
        width: 440px;
        max-width: 96vw;
        background: #0d1526;
        border-left: 1px solid rgba(255, 255, 255, .13);
        z-index: 99001;
        display: flex;
        flex-direction: column;
        transform: translateX(100%);
        transition: transform .30s cubic-bezier(.4, 0, .2, 1);
        box-shadow: -12px 0 50px rgba(0, 0, 0, .65);
        /* Ensure it is NOT a child of any backdrop-filter element visually */
        will-change: transform;
    }

    .detail-drawer.open {
        transform: translateX(0);
    }

    .drawer-header {
        display: flex;
        align-items: center;
        justify-content: space-between;
        padding: 22px 24px 16px;
        border-bottom: 1px solid rgba(255, 255, 255, .08);
        flex-shrink: 0;
        background: #0d1526;
    }

    .drawer-header h2 {
        font-size: 15px;
        font-weight: 700;
        color: #f1f5f9;
        margin: 0;
    }

    .drawer-close {
        background: rgba(255, 255, 255, .07);
        border: 1px solid rgba(255, 255, 255, .12);
        border-radius: 8px;
        color: #c9d1d9;
        font-size: 16px;
        width: 34px;
        height: 34px;
        display: flex;
        align-items: center;
        justify-content: center;
        cursor: pointer;
        transition: background .2s, color .2s;
        line-height: 1;
        flex-shrink: 0;
    }

    .drawer-close:hover {
        background: rgba(255, 255, 255, .16);
        color: #ffffff;
    }

    .drawer-body {
        flex: 1;
        overflow-y: auto;
        overflow-x: hidden;
        overscroll-behavior: contain;
        padding: 22px 24px 32px;
        display: flex;
        flex-direction: column;
        gap: 0;
        -webkit-overflow-scrolling: touch;
    }

    .drawer-body::-webkit-scrollbar {
        width: 5px;
    }

    .drawer-body::-webkit-scrollbar-track {
        background: rgba(255, 255, 255, .03);
    }

    .drawer-body::-webkit-scrollbar-thumb {
        background: rgba(255, 255, 255, .15);
        border-radius: 99px;
    }

    .drawer-photo {
        width: 100%;
        max-height: 210px;
        object-fit: cover;
        border-radius: 12px;
        margin-bottom: 18px;
        border: 1px solid rgba(255, 255, 255, .10);
    }

    .drawer-section-label {
        font-size: 10px;
        text-transform: uppercase;
        letter-spacing: .09em;
        color: #6366f1;
        font-weight: 700;
        margin: 20px 0 10px;
    }

    .drawer-section-label:first-child {
        margin-top: 0;
    }

    .drawer-field {
        display: flex;
        flex-direction: column;
        gap: 3px;
        margin-bottom: 13px;
    }

    .drawer-field-label {
        font-size: 10px;
        text-transform: uppercase;
        letter-spacing: .06em;
        color: #aab4c0;
        font-weight: 600;
    }

    .drawer-field-value {
        font-size: 13px;
        color: #e2e8f0;
        line-height: 1.55;
    }

    .drawer-desc-box {
        background: rgba(255, 255, 255, .04);
        border: 1px solid rgba(255, 255, 255, .08);
        border-radius: 10px;
        padding: 13px 15px;
        font-size: 13px;
        color: #c9d1d9;
        line-height: 1.65;
        white-space: pre-wrap;
        word-break: break-word;
        margin-bottom: 4px;
    }

    .drawer-cr-box {
        background: rgba(99, 102, 241, .07);
        border: 1px solid rgba(99, 102, 241, .20);
        border-radius: 10px;
        padding: 13px 15px;
        font-size: 12px;
        color: #a5b4fc;
        line-height: 1.55;
    }

    .drawer-score-chip {
        display: inline-flex;
        align-items: center;
        gap: 6px;
        border-radius: 12px;
        padding: 8px 18px;
        font-size: 18px;
        font-weight: 800;
        margin-bottom: 4px;
    }

    /* Full details "open drawer" button */
    .open-drawer-btn {
        background: rgba(99, 102, 241, .12);
        border: 1px solid rgba(99, 102, 241, .28);
        border-radius: 8px;
        color: #a5b4fc;
        font-size: 11px;
        cursor: pointer;
        padding: 5px 13px;
        font-family: inherit;
        font-weight: 600;
        transition: background .2s;
    }

    .open-drawer-btn:hover {
        background: rgba(99, 102, 241, .24);
    }
</style>
{% endblock %}

{% block profile_details %}{% endblock %}

{% block extra_content %}
<div class="dashboard-details">
    <h1>Priority Reports Dashboard</h1>
</div>

{# ── Top dashboard row: charts + asset health ── #}
<div class="dash-header">
    <div class="chart-panel">
        <div class="chart-title">📊 Active Reports by Priority</div>
        <div class="chart-wrap"><canvas id="priorityChart"></canvas></div>
    </div>
    <div class="chart-panel">
        <div class="chart-title">📈 Report Status Distribution</div>
        <div class="chart-wrap"><canvas id="statusChart"></canvas></div>
    </div>
    <div class="health-panel">
        <div class="chart-title">🔧 Asset Health</div>
        <div style="font-size:28px;font-weight:800;color:#e2e8f0;margin-bottom:4px">{{ total_assets|default:"0" }}</div>
        <div style="font-size:11px;color:#aab4c0;margin-bottom:14px">Total assets under you</div>
        <div class="health-row">
            <div class="health-bar-bg">
                <div class="health-bar-fill" id="healthyBar" style="background:#4ade80;width:0%"></div>
            </div>
            <span class="health-stat" style="color:#4ade80">{{ healthy_assets|default:"0" }} ✅</span>
        </div>
        <div style="font-size:11px;color:#aab4c0;margin-bottom:10px">Healthy (no active report)</div>
        <div class="health-row">
            <div class="health-bar-bg">
                <div class="health-bar-fill" id="faultyBar" style="background:#f87171;width:0%"></div>
            </div>
            <span class="health-stat" style="color:#f87171">{{ faulty_assets|default:"0" }} ⚠️</span>
        </div>
        <div style="font-size:11px;color:#aab4c0;margin-bottom:10px">Faulty (active reports)</div>
        <a href="{% url 'reports:admin_report_pdf' %}{% if f_status or f_criticality or f_classroom or f_building or f_search %}?status={{ f_status }}&criticality={{ f_criticality }}&classroom={{ f_classroom }}&building={{ f_building }}&q={{ f_search }}{% endif %}"
            target="_blank"
            style="display:inline-flex;align-items:center;gap:7px;margin-top:8px;background:rgba(99,102,241,.18);border:1px solid rgba(99,102,241,.35);border-radius:10px;padding:8px 16px;font-size:12px;color:#a5b4fc;text-decoration:none;font-weight:700;transition:all .2s"
            onmouseover="this.style.background='rgba(99,102,241,.30)'"
            onmouseout="this.style.background='rgba(99,102,241,.18)'">
            📄 Download PDF Report
        </a>
    </div>
</div>

{# ── Filter bar ── #}
<form method="get" class="filter-bar">
    <input name="q" value="{{ f_search }}" placeholder="Search…">
    <select name="status">
        <option value="">All Statuses</option>
        {% for st in report_statuses %}
        <option value="{{ st.val }}" {% if st.sel %}selected{% endif %}>{{ st.label }}</option>
        {% endfor %}
    </select>
    <select name="criticality">
        <option value="">All Criticalities</option>
        {% for cr in criticalities %}
        <option value="{{ cr.val }}" {% if cr.sel %}selected{% endif %}>{{ cr.label }}</option>
        {% endfor %}
    </select>
    <select name="classroom">
        <option value="">All Classrooms</option>
        {% for c in all_classrooms %}
        <option value="{{ c.id }}" {% if c.sel %}selected{% endif %}>{{ c.name }}</option>
        {% endfor %}
    </select>
    <select name="building">
        <option value="">All Buildings</option>
        {% for b in all_buildings %}
        <option value="{{ b.id }}" {% if b.sel %}selected{% endif %}>{{ b.name }}</option>
        {% endfor %}
    </select>
    <button type="submit">Filter</button>
    <a href="{% url 'reports:admin_reports' %}"
        style="display:inline-block;padding:7px 14px;border-radius:9px;font-size:12px;text-decoration:none;background:rgba(255,255,255,.06);border:1px solid rgba(255,255,255,.12);color:#b0bec5;">Clear</a>
</form>

{% if request.GET.show_resolved == '1' %}
<a href="?{% if f_status %}status={{ f_status }}&{% endif %}{% if f_criticality %}criticality={{ f_criticality }}&{% endif %}{% if f_classroom %}classroom={{ f_classroom }}&{% endif %}{% if f_building %}building={{ f_building }}&{% endif %}{% if f_search %}q={{ f_search }}&{% endif %}"
    style="display:inline-flex;align-items:center;gap:7px;margin-bottom:14px;background:rgba(99,102,241,.18);border:1px solid rgba(99,102,241,.35);border-radius:10px;padding:8px 16px;font-size:12px;color:#a5b4fc;text-decoration:none;font-weight:700;transition:all .2s"
    onmouseover="this.style.background='rgba(99,102,241,.30)'" onmouseout="this.style.background='rgba(99,102,241,.18)'">
    ⬅ Hide Resolved / Back to Active Issues
</a>
<p style="font-size:12px;color:#aab4c0;margin-bottom:14px">Showing all resolved &amp; rejected reports</p>
{% else %}
<a href="?{% if f_status %}status={{ f_status }}&{% endif %}{% if f_criticality %}criticality={{ f_criticality }}&{% endif %}{% if f_classroom %}classroom={{ f_classroom }}&{% endif %}{% if f_building %}building={{ f_building }}&{% endif %}{% if f_search %}q={{ f_search }}&{% endif %}show_resolved=1"
    style="display:inline-flex;align-items:center;gap:7px;margin-bottom:14px;background:rgba(74,222,128,.10);border:1px solid rgba(74,222,128,.25);border-radius:10px;padding:8px 16px;font-size:12px;color:#4ade80;text-decoration:none;font-weight:700;transition:all .2s"
    onmouseover="this.style.background='rgba(74,222,128,.20)'" onmouseout="this.style.background='rgba(74,222,128,.10)'">
    ✅ Show Resolved Issues
</a>
<p style="font-size:12px;color:#aab4c0;margin-bottom:14px">Showing active reports (excluding resolved &amp; rejected) — <a href="?{% if f_search %}q={{ f_search }}&{% endif %}show_resolved=1" style="color:#6366f1;text-decoration:none;">view resolved</a></p>
{% endif %}

{# ── Report list ── #}
{% if request.GET.show_resolved == '1' %}
{% with show_all=True %}
{% for report in reports %}{% if show_all or report.status != 'resolved' and report.status != 'rejected' %}
<div class="report-row">
    {% if report.priority_score >= 20 %}<div class="score-badge score-crit">{{ report.priority_score }}</div>
    {% elif report.priority_score >= 12 %}<div class="score-badge score-high">{{ report.priority_score }}</div>
    {% elif report.priority_score >= 6 %}<div class="score-badge score-med">{{ report.priority_score }}</div>
    {% else %}<div class="score-badge score-low">{{ report.priority_score }}</div>{% endif %}

    <div>
        <div class="ri-inner">
            <div class="ri-content">
                <div class="ri-title">
                    {% if report.asset %}🔧 {{ report.asset.get_asset_type_display }} ({{ report.asset.identifier }}) —
                    {% endif %}{{ report.classroom.name }}
                    {% if report.classroom.is_exam_hall %}<span class="badge b-high"
                        style="font-size:10px;margin-left:4px">EXAM</span>{% endif %}
                </div>
                <div class="ri-meta">
                    <span>👤 {{ report.reported_by.username }}{% if report.reported_by.full_name %} · {{ report.reported_by.full_name }}{% endif %}</span>
                    <span>🏢 {{ report.classroom.floor.building.name }}</span>
                    <span>📅 {{ report.created_at|date:"d M Y, g:i A" }}</span>
                    <span class="badge {{ report.criticality_css_class }}">{{ report.get_criticality_display }}</span>
                    <span class="badge {{ report.status_css_class }}">{{ report.get_status_display }}</span>
                </div>
                <div class="ri-desc">{{ report.description|truncatechars:180 }}</div>
                {% if report.cr_comment %}<div
                    style="font-size:11px;color:#aab4c0;background:rgba(255,255,255,.03);border:1px solid rgba(255,255,255,.06);border-radius:8px;padding:6px 12px;margin-bottom:8px">
                    CR Note: {{ report.cr_comment }}</div>{% endif %}
                <form method="post" action="{% url 'reports:admin_update_status' report.id %}" class="status-form">
                    {% csrf_token %}
                    <select name="new_status">
                        <option value="in_progress" {% if report.check_is_in_progress %}selected{% endif %}>In Progress</option>
                        <option value="resolved" {% if report.check_is_resolved %}selected{% endif %}>Resolved</option>
                        <option value="rejected" {% if report.check_is_rejected %}selected{% endif %}>Reject</option>
                    </select>
                    <button type="submit" class="update-btn">Update</button>
                </form>
                {# Slide-out drawer trigger #}
                <button class="open-drawer-btn" onclick="openDrawer({{ report.id }})" style="margin-top:8px;">
                    📋 Full Details
                </button>
            </div>
            {% if report.photo %}
            <img src="{{ report.photo.url }}" class="ri-photo-thumb" alt="photo" onclick="openDrawer({{ report.id }})">
            {% endif %}
        </div>
    </div>
</div>

{# Hidden full-detail data (read instantly by drawer JS — no re-render) #}
<div id="rdata-{{ report.id }}" style="display:none" data-id="{{ report.id }}"
    data-classroom="{{ report.classroom.name }} — {{ report.classroom.floor.building.name }}"
    data-asset="{% if report.asset %}{{ report.asset.get_asset_type_display }} ({{ report.asset.identifier }}){% endif %}"
    data-reporter="{{ report.reported_by.username }}{% if report.reported_by.full_name %} · {{ report.reported_by.full_name }}{% endif %}"
    data-submitted="{{ report.created_at|date:'d M Y, g:i A' }}"
    data-updated="{{ report.updated_at|date:'d M Y, g:i A' }}" data-criticality="{{ report.get_criticality_display }}"
    data-crit-cls="{{ report.criticality_css_class }}" data-status="{{ report.get_status_display }}"
    data-status-cls="{{ report.status_css_class }}" data-score="{{ report.priority_score }}"
    data-score-cls="{% if report.priority_score >= 20 %}score-crit{% elif report.priority_score >= 12 %}score-high{% elif report.priority_score >= 6 %}score-med{% else %}score-low{% endif %}"
    data-desc="{{ report.description|escapejs }}"
    data-cr-comment="{% if report.cr_comment %}{{ report.cr_comment|escapejs }}{% endif %}"
    data-photo="{% if report.photo %}{{ report.photo.url }}{% endif %}"></div>
{% endif %}{% endfor %}
{% endwith %}
{% else %}
{% with show_all=False %}
{% for report in reports %}{% if show_all or report.status != 'resolved' and report.status != 'rejected' %}
<div class="report-row">
    {% if report.priority_score >= 20 %}<div class="score-badge score-crit">{{ report.priority_score }}</div>
    {% elif report.priority_score >= 12 %}<div class="score-badge score-high">{{ report.priority_score }}</div>
    {% elif report.priority_score >= 6 %}<div class="score-badge score-med">{{ report.priority_score }}</div>
    {% else %}<div class="score-badge score-low">{{ report.priority_score }}</div>{% endif %}

    <div>
        <div class="ri-inner">
            <div class="ri-content">
                <div class="ri-title">
                    {% if report.asset %}🔧 {{ report.asset.get_asset_type_display }} ({{ report.asset.identifier }}) —
                    {% endif %}{{ report.classroom.name }}
                    {% if report.classroom.is_exam_hall %}<span class="badge b-high"
                        style="font-size:10px;margin-left:4px">EXAM</span>{% endif %}
                </div>
                <div class="ri-meta">
                    <span>👤 {{ report.reported_by.username }}{% if report.reported_by.full_name %} · {{ report.reported_by.full_name }}{% endif %}</span>
                    <span>🏢 {{ report.classroom.floor.building.name }}</span>
                    <span>📅 {{ report.created_at|date:"d M Y, g:i A" }}</span>
                    <span class="badge {{ report.criticality_css_class }}">{{ report.get_criticality_display }}</span>
                    <span class="badge {{ report.status_css_class }}">{{ report.get_status_display }}</span>
                </div>
                <div class="ri-desc">{{ report.description|truncatechars:180 }}</div>
                {% if report.cr_comment %}<div
                    style="font-size:11px;color:#aab4c0;background:rgba(255,255,255,.03);border:1px solid rgba(255,255,255,.06);border-radius:8px;padding:6px 12px;margin-bottom:8px">
                    CR Note: {{ report.cr_comment }}</div>{% endif %}
                <form method="post" action="{% url 'reports:admin_update_status' report.id %}" class="status-form">
                    {% csrf_token %}
                    <select name="new_status">
                        <option value="in_progress" {% if report.check_is_in_progress %}selected{% endif %}>In Progress</option>
                        <option value="resolved" {% if report.check_is_resolved %}selected{% endif %}>Resolved</option>
                        <option value="rejected" {% if report.check_is_rejected %}selected{% endif %}>Reject</option>
                    </select>
                    <button type="submit" class="update-btn">Update</button>
                </form>
                {# Slide-out drawer trigger #}
                <button class="open-drawer-btn" onclick="openDrawer({{ report.id }})" style="margin-top:8px;">
                    📋 Full Details
                </button>
            </div>
            {% if report.photo %}
            <img src="{{ report.photo.url }}" class="ri-photo-thumb" alt="photo" onclick="openDrawer({{ report.id }})">
            {% endif %}
        </div>
    </div>
</div>

{# Hidden full-detail data (read instantly by drawer JS — no re-render) #}
<div id="rdata-{{ report.id }}" style="display:none" data-id="{{ report.id }}"
    data-classroom="{{ report.classroom.name }} — {{ report.classroom.floor.building.name }}"
    data-asset="{% if report.asset %}{{ report.asset.get_asset_type_display }} ({{ report.asset.identifier }}){% endif %}"
    data-reporter="{{ report.reported_by.username }}{% if report.reported_by.full_name %} · {{ report.reported_by.full_name }}{% endif %}"
    data-submitted="{{ report.created_at|date:'d M Y, g:i A' }}"
    data-updated="{{ report.updated_at|date:'d M Y, g:i A' }}" data-criticality="{{ report.get_criticality_display }}"
    data-crit-cls="{{ report.criticality_css_class }}" data-status="{{ report.get_status_display }}"
    data-status-cls="{{ report.status_css_class }}" data-score="{{ report.priority_score }}"
    data-score-cls="{% if report.priority_score >= 20 %}score-crit{% elif report.priority_score >= 12 %}score-high{% elif report.priority_score >= 6 %}score-med{% else %}score-low{% endif %}"
    data-desc="{{ report.description|escapejs }}"
    data-cr-comment="{% if report.cr_comment %}{{ report.cr_comment|escapejs }}{% endif %}"
    data-photo="{% if report.photo %}{{ report.photo.url }}{% endif %}"></div>
{% endif %}{% endfor %}
{% endwith %}
{% if not reports %}<p class="empty">No reports match your current filters.</p>{% endif %}
{% endif %}



<script>
    // ── Charts ──
    var chartDefaults = {
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
            legend: {
                position: 'bottom',
                labels: { color: '#c9d1d9', font: { size: 11 }, boxWidth: 14, padding: 12 }
            }
        }
    };

    new Chart(document.getElementById('priorityChart'), {
        type: 'doughnut',
        data: {
            labels: ['High', 'Medium', 'Low'],
            datasets: [{
                data: [
                    {{ criticality_counts.high }},
                    {{ criticality_counts.medium }},
                    {{ criticality_counts.low }}
                ],
                backgroundColor: [
                    'rgba(239,68,68,.75)',
                    'rgba(251,191,36,.75)',
                    'rgba(148,163,184,.50)'
                ],
                borderColor: [
                    'rgba(239,68,68,1)',
                    'rgba(251,191,36,1)',
                    'rgba(148,163,184,.9)'
                ],
                borderWidth: 2
            }]
        },
        options: chartDefaults
    });

    new Chart(document.getElementById('statusChart'), {
        type: 'doughnut',
        data: {
            labels: ['Pending CR', 'Accepted', 'In Progress', 'Resolved', 'Declined', 'Rejected'],
            datasets: [{
                data: [
                    {{ status_counts.pending }},
            {{ status_counts.accepted }},
                    {{ status_counts.in_progress }},
        {{ status_counts.resolved }},
        {{ status_counts.declined }},
        {{ status_counts.rejected }}
                ],
        backgroundColor: [
        'rgba(251,191,36,.65)',
        'rgba(74,222,128,.65)',
        'rgba(59,130,246,.65)',
        'rgba(99,102,241,.65)',
        'rgba(248,113,113,.65)',
        'rgba(148,163,184,.45)'
    ],
        borderColor: [
        'rgba(251,191,36,1)',
        'rgba(74,222,128,1)',
        'rgba(59,130,246,1)',
        'rgba(99,102,241,1)',
        'rgba(248,113,113,1)',
        'rgba(148,163,184,.8)'
    ],
        borderWidth: 2
            }]
        },
        options: chartDefaults
    });

    // ── Asset health bars ──
    (function () {
        var total = parseInt("{{ total_assets|default:'0' }}", 10);
        var healthy = parseInt("{{ healthy_assets|default:'0' }}", 10);
        var faulty = parseInt("{{ faulty_assets|default:'0' }}", 10);
        function pct(n) { return total > 0 ? Math.round(n / total * 100) : 0; }
        document.getElementById('healthyBar').style.width = pct(healthy) + '%';
        document.getElementById('faultyBar').style.width = pct(faulty) + '%';
    })();

    // ── Slide-out Drawer ──
    function openDrawer(id) {
        var d = document.getElementById('rdata-' + id);
        if (!d) return;

        // Title
        document.getElementById('drawerTitle').textContent = 'Report #' + id;

        var photo = d.dataset.photo;
        var crComment = d.dataset.crComment;
        var desc = d.dataset.desc;

        var html = '';

        // Photo
        if (photo) {
            html += '<img src="' + photo + '" class="drawer-photo" alt="Evidence photo">';
        }

        // Score chip
        var scoreCls = d.dataset.scoreCls;
        html += '<div class="drawer-section-label">Priority</div>';
        html += '<div class="drawer-score-chip ' + scoreCls + '" style="font-size:18px;font-weight:800;display:inline-block;padding:8px 18px;border-radius:12px;margin-bottom:4px;">';
        html += d.dataset.score + ' pts</div>';

        // Core fields
        html += '<div class="drawer-section-label" style="margin-top:18px">Report Info</div>';

        html += field('Classroom', d.dataset.classroom);
        if (d.dataset.asset) html += field('Asset', d.dataset.asset);
        html += field('Reporter', d.dataset.reporter);
        html += field('Submitted', d.dataset.submitted);

        // Badges inline
        html += '<div class="drawer-field">';
        html += '<div class="drawer-field-label">Criticality</div>';
        html += '<div><span class="badge ' + d.dataset.critCls + '">' + d.dataset.criticality + '</span></div></div>';

        html += '<div class="drawer-field">';
        html += '<div class="drawer-field-label">Status</div>';
        html += '<div><span class="badge ' + d.dataset.statusCls + '">' + d.dataset.status + '</span></div></div>';

        // Description
        html += '<div class="drawer-section-label">Description</div>';
        html += '<div class="drawer-desc-box">' + escHtml(desc) + '</div>';

        // CR Section
        if (crComment) {
            html += '<div class="drawer-section-label">CR Decision</div>';
            html += '<div class="drawer-cr-box">';
            html += '<div style="margin-bottom:6px">' + escHtml(crComment) + '</div>';
            html += '<div style="font-size:10px;color:#6366f1;margin-top:6px">Updated: ' + d.dataset.updated + '</div>';
            html += '</div>';
        }

        var drawerBody = document.getElementById('drawerBody');
        drawerBody.innerHTML = html;
        drawerBody.scrollTop = 0;
        document.getElementById('drawerOverlay').classList.add('open');
        document.getElementById('detailDrawer').classList.add('open');
        // Lock body scroll but keep drawer scrollable
        document.body.style.overflow = 'hidden';
        document.body.style.paddingRight = (window.innerWidth - document.documentElement.clientWidth) + 'px';
    }

    function closeDrawer() {
        document.getElementById('drawerOverlay').classList.remove('open');
        document.getElementById('detailDrawer').classList.remove('open');
        document.body.style.overflow = '';
        document.body.style.paddingRight = '';
    }

    function field(label, value) {
        return '<div class="drawer-field"><div class="drawer-field-label">' + label +
            '</div><div class="drawer-field-value">' + escHtml(value) + '</div></div>';
    }

    function escHtml(str) {
        if (!str) return '—';
        return str.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
    }

    // Close drawer on Escape key
    document.addEventListener('keydown', function (e) {
        if (e.key === 'Escape') closeDrawer();
    });
</script>
{% endblock %}

{% block extra_scripts %}

<div class="drawer-overlay" id="drawerOverlay" onclick="closeDrawer()"></div>
<div class="detail-drawer" id="detailDrawer">
    <div class="drawer-header">
        <h2 id="drawerTitle">Report Details</h2>
        <button class="drawer-close" onclick="closeDrawer()" title="Close (Esc)">✕</button>
    </div>
    <div class="drawer-body" id="drawerBody">
        <!-- Populated by openDrawer() JS -->
    </div>
</div>
{% endblock %}
```

---

### File: `login_backend/reports/templates/reports/my_reports.html`

```html
{% extends 'base_dashboard.html' %}
{% block title %}My Reports{% endblock %}
{% block extra_head %}
<style>
    .card { max-width: 900px !important; }
    .report-list { display: flex; flex-direction: column; gap: 18px; margin-top: 8px; }
    .report-card {
        background: rgba(255,255,255,0.04); border: 1px solid rgba(255,255,255,0.08);
        border-radius: 16px; padding: 20px 22px; transition: border-color 0.2s;
    }
    .report-card:hover { border-color: rgba(255,255,255,0.15); }
    .report-header { display: flex; justify-content: space-between; align-items: flex-start; gap: 12px; margin-bottom: 6px; }
    .report-title { font-size: 14px; font-weight: 600; color: #f1f5f9; }
    .report-meta { font-size: 12px; color: #b0bec5; display: flex; gap: 12px; flex-wrap: wrap; margin-bottom: 12px; }
    .report-desc { font-size: 13px; color: #c9d1d9; margin-bottom: 16px; white-space: pre-wrap; word-break: break-word; line-height: 1.6; }
    .status-badge {
        display: inline-block; border-radius: 20px; padding: 4px 12px;
        font-size: 11px; font-weight: 700; text-transform: uppercase;
        letter-spacing: 0.05em; white-space: nowrap; flex-shrink: 0;
    }
    .status-pending_cr { background:rgba(251,191,36,.12); color:#fbbf24; border:1px solid rgba(251,191,36,.25); }
    .status-accepted   { background:rgba(74,222,128,.10); color:#4ade80; border:1px solid rgba(74,222,128,.22); }
    .status-declined   { background:rgba(248,113,113,.10); color:#f87171; border:1px solid rgba(248,113,113,.22); }
    .status-in_progress{ background:rgba(59,130,246,.12); color:#60a5fa; border:1px solid rgba(59,130,246,.25); }
    .status-resolved   { background:rgba(99,102,241,.12); color:#a5b4fc; border:1px solid rgba(99,102,241,.25); }
    .status-rejected   { background:rgba(100,116,139,.12); color:#c9d1d9; border:1px solid rgba(100,116,139,.22); }

    /* ── Status Tracker ── */
    .tracker { display: flex; align-items: flex-start; gap: 0; margin: 14px 0 6px; overflow-x: auto; padding-bottom: 4px; }
    .tracker-step { display: flex; flex-direction: column; align-items: center; flex: 1; min-width: 72px; position: relative; }
    .tracker-step:not(:last-child)::after {
        content: ''; position: absolute; top: 13px; left: 50%;
        width: 100%; height: 2px; background: rgba(255,255,255,0.08); z-index: 0;
    }
    .tracker-step.done:not(:last-child)::after { background: #4ade80; }
    .tracker-step.active:not(:last-child)::after { background: linear-gradient(to right, #4ade80 0%, rgba(255,255,255,0.08) 100%); }
    .tracker-dot {
        width: 26px; height: 26px; border-radius: 50%;
        display: flex; align-items: center; justify-content: center;
        font-size: 12px; font-weight: 700;
        border: 2px solid rgba(255,255,255,0.12);
        background: rgba(255,255,255,0.05); color: #aab4c0;
        position: relative; z-index: 1; transition: all 0.3s;
    }
    .tracker-step.done .tracker-dot { background: rgba(74,222,128,0.18); border-color: #4ade80; color: #4ade80; }
    .tracker-step.active .tracker-dot {
        background: rgba(99,102,241,0.20); border-color: #6366f1; color: #a5b4fc;
        box-shadow: 0 0 10px rgba(99,102,241,0.40); animation: pulse-dot 2s ease-in-out infinite;
    }
    .tracker-step.failed .tracker-dot { background: rgba(248,113,113,0.15); border-color: #f87171; color: #f87171; }
    @keyframes pulse-dot {
        0%,100% { box-shadow: 0 0 8px rgba(99,102,241,0.40); }
        50%      { box-shadow: 0 0 18px rgba(99,102,241,0.70); }
    }
    .tracker-label {
        font-size: 10px; text-align: center; margin-top: 6px;
        color: #6b7a8d; line-height: 1.3; max-width: 70px;
        font-weight: 600; text-transform: uppercase; letter-spacing: 0.04em;
    }
    .tracker-step.done .tracker-label  { color: #4ade80; }
    .tracker-step.active .tracker-label { color: #a5b4fc; }
    .tracker-step.failed .tracker-label { color: #f87171; }

    .cr-comment-block {
        background: rgba(255,255,255,0.03); border: 1px solid rgba(255,255,255,0.07);
        border-radius: 10px; padding: 10px 14px; font-size: 12px; color: #c9d1d9; margin-top: 10px;
    }
    .cr-comment-block strong { color: #b0bec5; font-size: 11px; text-transform: uppercase; letter-spacing: 0.05em; }
    .new-report-btn {
        display: inline-flex; align-items: center; gap: 7px;
        background: #ffffff; color: #0f172a; border: none; border-radius: 12px;
        padding: 10px 20px; font-size: 13px; font-weight: 700; text-decoration: none;
        margin-bottom: 20px; transition: all 0.2s ease; font-family: inherit;
    }
    .new-report-btn:hover { background: #f1f5f9; box-shadow: 0 0 20px rgba(255,255,255,0.20); }
    .empty-state { font-size: 14px; color: #aab4c0; font-style: italic; padding: 30px 0; text-align: center; }

    /* ── Edit / Delete action buttons ── */
    .report-actions { display: flex; gap: 8px; margin-top: 12px; flex-wrap: wrap; }
    .btn-edit {
        display: inline-flex; align-items: center; gap: 6px;
        background: rgba(99,102,241,.14); border: 1px solid rgba(99,102,241,.30);
        border-radius: 9px; color: #a5b4fc; padding: 6px 14px;
        font-size: 12px; font-weight: 600; text-decoration: none;
        font-family: inherit; cursor: pointer; transition: background .2s;
    }
    .btn-edit:hover { background: rgba(99,102,241,.26); }
    .btn-delete {
        display: inline-flex; align-items: center; gap: 6px;
        background: rgba(239,68,68,.10); border: 1px solid rgba(239,68,68,.26);
        border-radius: 9px; color: #f87171; padding: 6px 14px;
        font-size: 12px; font-weight: 600; font-family: inherit;
        cursor: pointer; transition: background .2s;
    }
    .btn-delete:hover { background: rgba(239,68,68,.22); }
    .pending-note {
        font-size: 11px; color: #6b7a8d; font-style: italic; margin-top: 2px;
    }

    /* ── Delete confirm overlay ── */
    .del-overlay {
        display: none; position: fixed; inset: 0;
        background: rgba(0,0,0,.65); backdrop-filter: blur(4px);
        z-index: 9999; align-items: center; justify-content: center;
    }
    .del-overlay.open { display: flex; }
    .del-dialog {
        background: #0d1526; border: 1px solid rgba(255,255,255,.13);
        border-radius: 18px; padding: 32px 28px; max-width: 380px; width: 90%;
        box-shadow: 0 20px 60px rgba(0,0,0,.7);
        display: flex; flex-direction: column; gap: 16px;
    }
    .del-dialog h3 { margin: 0; font-size: 16px; font-weight: 700; color: #f1f5f9; }
    .del-dialog p  { margin: 0; font-size: 13px; color: #b0bec5; line-height: 1.6; }
    .del-dialog-btns { display: flex; gap: 10px; justify-content: flex-end; }
    .del-cancel {
        background: rgba(255,255,255,.07); border: 1px solid rgba(255,255,255,.13);
        border-radius: 9px; color: #c9d1d9; padding: 8px 18px;
        font-size: 13px; font-weight: 600; cursor: pointer; font-family: inherit;
    }
    .del-cancel:hover { background: rgba(255,255,255,.14); }
    .del-confirm {
        background: rgba(239,68,68,.18); border: 1px solid rgba(239,68,68,.35);
        border-radius: 9px; color: #f87171; padding: 8px 18px;
        font-size: 13px; font-weight: 700; cursor: pointer; font-family: inherit;
    }
    .del-confirm:hover { background: rgba(239,68,68,.32); }
</style>
{% endblock %}

{% block extra_content %}
<div class="dashboard-details"><h1>My Reports</h1></div>
<a href="{% url 'reports:select_classroom' %}" class="new-report-btn">+ Submit New Report</a>

{% if reports %}
<div class="report-list">
    {% for report in reports %}
    <div class="report-card">
        <div class="report-header">
            <div class="report-title">
                {% if report.asset %}🔧 {{ report.asset.get_asset_type_display }} ({{ report.asset.identifier }})
                {% else %}⚠️ Other Issue{% endif %}
                &mdash; {{ report.classroom.name }}
            </div>
            <span class="status-badge status-{{ report.status }}">{{ report.get_status_display }}</span>
        </div>
        <div class="report-meta">
            <span>📅 {{ report.created_at|date:"d M Y, g:i A" }}</span>
            <span>🏢 {{ report.classroom.floor.building.name }}</span>
            <span>⚡ {{ report.get_criticality_display }}</span>
            <span>🎯 Priority Score: {{ report.priority_score }}</span>
        </div>
        <div class="report-desc">{{ report.description|truncatechars:200 }}</div>

        {# ── Status Tracker ── #}
        <div class="tracker">

            {# Step 1: Submitted — always done #}
            <div class="tracker-step done">
                <div class="tracker-dot">✓</div>
                <div class="tracker-label">Submitted</div>
            </div>

            {# Step 2: CR Review #}
            {% if report.status == 'pending_cr' %}
            <div class="tracker-step active">
                <div class="tracker-dot">⏳</div>
                <div class="tracker-label">CR Review</div>
            </div>
            {% else %}
            <div class="tracker-step done">
                <div class="tracker-dot">✓</div>
                <div class="tracker-label">CR Review</div>
            </div>
            {% endif %}

            {# Step 3: CR Decision #}
            {% if report.status == 'pending_cr' %}
            <div class="tracker-step">
                <div class="tracker-dot">–</div>
                <div class="tracker-label">CR Decision</div>
            </div>
            {% elif report.status == 'declined' %}
            <div class="tracker-step failed">
                <div class="tracker-dot">✕</div>
                <div class="tracker-label">Declined</div>
            </div>
            {% else %}
            <div class="tracker-step done">
                <div class="tracker-dot">✓</div>
                <div class="tracker-label">CR Accepted</div>
            </div>
            {% endif %}

            {# Step 4: Admin Action #}
            {% if report.status == 'pending_cr' or report.status == 'accepted' %}
            <div class="tracker-step">
                <div class="tracker-dot">–</div>
                <div class="tracker-label">Admin Action</div>
            </div>
            {% elif report.status == 'declined' %}
            <div class="tracker-step failed">
                <div class="tracker-dot">✕</div>
                <div class="tracker-label">Admin Action</div>
            </div>
            {% elif report.status == 'in_progress' %}
            <div class="tracker-step active">
                <div class="tracker-dot">🔧</div>
                <div class="tracker-label">In Progress</div>
            </div>
            {% elif report.status == 'rejected' %}
            <div class="tracker-step failed">
                <div class="tracker-dot">✕</div>
                <div class="tracker-label">Rejected</div>
            </div>
            {% else %}
            <div class="tracker-step done">
                <div class="tracker-dot">✓</div>
                <div class="tracker-label">Admin Action</div>
            </div>
            {% endif %}

            {# Step 5: Resolved #}
            {% if report.status == 'resolved' %}
            <div class="tracker-step done">
                <div class="tracker-dot">✓</div>
                <div class="tracker-label">Resolved 🎉</div>
            </div>
            {% elif report.status == 'rejected' or report.status == 'declined' %}
            <div class="tracker-step failed">
                <div class="tracker-dot">✕</div>
                <div class="tracker-label">Closed</div>
            </div>
            {% else %}
            <div class="tracker-step">
                <div class="tracker-dot">–</div>
                <div class="tracker-label">Resolved</div>
            </div>
            {% endif %}

        </div>{# end tracker #}

        {% if report.cr_comment %}
        <div class="cr-comment-block">
            <strong>CR {% if report.status == 'declined' %}Declined{% else %}Comment{% endif %}:</strong><br>{{ report.cr_comment }}
        </div>
        {% endif %}

        {# ── Edit / Delete (only while pending CR review) ── #}
        {% if report.status == 'pending_cr' %}
        <div class="report-actions">
            <a href="{% url 'reports:edit_report' report.id %}" class="btn-edit">✏️ Edit</a>
            <button type="button" class="btn-delete"
                onclick="confirmDelete({{ report.id }}, '{{ report.classroom.name|escapejs }}')">🗑️ Delete</button>
        </div>
        <p class="pending-note">✏️ Editable until CR reviews this report.</p>
        {% endif %}

    </div>
    {% endfor %}
</div>
{% else %}
<p class="empty-state">You have not submitted any reports yet. Click the button above to report a faulty classroom asset.</p>
{% endif %}

{% endblock %}

{% block extra_scripts %}
{# ── Delete confirmation overlay ── #}
{# Must be in extra_scripts (outside .card) — .card has backdrop-filter    #}
{# which breaks position:fixed on descendants. Here it's a direct body child. #}
<div class="del-overlay" id="delOverlay">
    <div class="del-dialog">
        <h3>🗑️ Delete Report?</h3>
        <p id="delMsg">Are you sure you want to delete this report? This action cannot be undone.</p>
        <div class="del-dialog-btns">
            <button class="del-cancel" onclick="cancelDelete()">Cancel</button>
            <form id="delForm" method="post" action="">
                {% csrf_token %}
                <button type="submit" class="del-confirm">Yes, Delete</button>
            </form>
        </div>
    </div>
</div>

<script>
    function confirmDelete(id, classroom) {
        document.getElementById('delMsg').textContent =
            'Delete report for "' + classroom + '"? This cannot be undone.';
        document.getElementById('delForm').action = '/reports/my-reports/' + id + '/delete/';
        document.getElementById('delOverlay').classList.add('open');
    }
    function cancelDelete() {
        document.getElementById('delOverlay').classList.remove('open');
    }
    document.getElementById('delOverlay').addEventListener('click', function(e) {
        if (e.target === this) cancelDelete();
    });
    document.addEventListener('keydown', function(e) {
        if (e.key === 'Escape') cancelDelete();
    });
</script>
{% endblock %}


```

---

### File: `login_backend/reports/templates/reports/admin_report_pdf.html`

```html
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <title>Reports PDF — {{ user.username }}</title>
  <style>
  *{box-sizing:border-box;margin:0;padding:0}
  body{font-family:sans-serif;font-size:12px;color:#111;background:#fff;padding:20px}
  h1{font-size:20px;margin-bottom:4px}
  .sub{font-size:11px;color:#555;margin-bottom:18px}
  /* Summary boxes */
  .summary{display:flex;gap:12px;margin-bottom:20px;flex-wrap:wrap}
  .sbox{border:1px solid #ccc;border-radius:8px;padding:10px 16px;min-width:100px;text-align:center}
  .sbox .num{font-size:22px;font-weight:800}
  .sbox .lbl{font-size:10px;text-transform:uppercase;color:#555;margin-top:2px}
  .sbox.crit .num{color:#dc2626} .sbox.high .num{color:#d97706}
  .sbox.med .num{color:#4f46e5}  .sbox.low .num{color:#6b7280}
  .sbox.healthy .num{color:#16a34a} .sbox.faulty .num{color:#dc2626}
  /* Report card */
  .report-card{border:1px solid #ddd;border-radius:8px;padding:12px;margin-bottom:12px;page-break-inside:avoid;display:grid;grid-template-columns:auto 1fr auto;gap:10px}
  .score{width:44px;height:44px;border-radius:8px;display:flex;align-items:center;justify-content:center;font-size:14px;font-weight:800;border:2px solid}
  .score.crit{background:#fee2e2;border-color:#dc2626;color:#dc2626}
  .score.high{background:#fef3c7;border-color:#d97706;color:#d97706}
  .score.med{background:#e0e7ff;border-color:#4f46e5;color:#4f46e5}
  .score.low{background:#f3f4f6;border-color:#9ca3af;color:#6b7280}
  .report-title{font-size:13px;font-weight:700;margin-bottom:3px}
  .report-meta{font-size:10px;color:#555;margin-bottom:4px}
  .report-desc{font-size:11px;color:#333;margin-bottom:4px}
  .cr-note{font-size:10px;color:#555;border-left:3px solid #ccc;padding-left:8px;margin-bottom:4px}
  .status-badge{display:inline-block;border-radius:6px;padding:2px 8px;font-size:10px;font-weight:700}
  .thumb{width:70px;height:70px;object-fit:cover;border-radius:6px;border:1px solid #ddd}
  @media print{body{padding:10px}.no-print{display:none!important}}
  .no-print{margin-bottom:16px}
  </style>
</head>
<body>
<div class="no-print">
  <button onclick="window.print()" style="background:#4f46e5;color:#fff;border:none;border-radius:8px;padding:10px 24px;font-size:13px;cursor:pointer;font-weight:700">🖨️ Print / Save as PDF</button>
  <a href="javascript:history.back()" style="margin-left:12px;color:#4f46e5;font-size:13px">← Back</a>
</div>

<h1>Reports Summary</h1>
<div class="sub">Admin: {{ user.username }} {% if user.full_name %}({{ user.full_name }}){% endif %} · Generated: {% now "d M Y, g:i A" %}</div>

<div class="summary">
  <div class="sbox crit"><div class="num">{{ tier_critical }}</div><div class="lbl">🔴 Critical</div></div>
  <div class="sbox high"><div class="num">{{ tier_high }}</div><div class="lbl">🟡 High</div></div>
  <div class="sbox med"><div class="num">{{ tier_medium }}</div><div class="lbl">🔵 Medium</div></div>
  <div class="sbox low"><div class="num">{{ tier_low }}</div><div class="lbl">⚪ Low</div></div>
  <div class="sbox healthy"><div class="num">{{ healthy_assets }}</div><div class="lbl">✅ Healthy Assets</div></div>
  <div class="sbox faulty"><div class="num">{{ faulty_assets }}</div><div class="lbl">⚠️ Faulty Assets</div></div>
</div>

{% for report in reports %}
<div class="report-card">
  {% if report.priority_score >= 80 %}<div class="score crit">{{ report.priority_score }}</div>
  {% elif report.priority_score >= 50 %}<div class="score high">{{ report.priority_score }}</div>
  {% elif report.priority_score >= 20 %}<div class="score med">{{ report.priority_score }}</div>
  {% else %}<div class="score low">{{ report.priority_score }}</div>{% endif %}

  <div>
    <div class="report-title">
      {% if report.asset %}{{ report.asset.get_asset_type_display }} ({{ report.asset.identifier }}) — {% endif %}{{ report.classroom.name }}, {{ report.classroom.floor.building.name }}
    </div>
    <div class="report-meta">
      Reporter: {{ report.reported_by.username }}{% if report.reported_by.full_name %} ({{ report.reported_by.full_name }}){% endif %} ·
      Submitted: {{ report.created_at|date:"d M Y, g:i A" }} ·
      Criticality: {{ report.get_criticality_display }} ·
      <span class="status-badge">{{ report.get_status_display }}</span>
    </div>
    <div class="report-desc">{{ report.description }}</div>
    {% if report.cr_comment %}<div class="cr-note">CR: {{ report.cr_comment }} ({{ report.updated_at|date:"d M Y, g:i A" }})</div>{% endif %}
  </div>

  {% if report.photo %}<img src="{{ report.photo.url }}" class="thumb" alt="photo">{% else %}<div style="width:70px"></div>{% endif %}
</div>
{% endfor %}

{% if not reports %}<p style="color:#555;font-style:italic">No reports found.</p>{% endif %}
</body>
</html>

```

---

### File: `login_backend/reports/templates/reports/cr_moderate.html`

```html
{% extends 'base_dashboard.html' %}
{% block title %}CR Moderation Panel{% endblock %}
{% block extra_head %}
<style>
    .card {
        max-width: 900px !important;
    }

    .back-link {
        display: inline-flex;
        align-items: center;
        gap: 7px;
        color: #b0bec5;
        font-size: 13px;
        text-decoration: none;
        margin-bottom: 16px;
        transition: color .2s
    }

    .back-link:hover {
        color: #c9d1d9
    }

    .info-chip {
        display: inline-block;
        background: rgba(255, 255, 255, .06);
        border: 1px solid rgba(255, 255, 255, .10);
        border-radius: 20px;
        padding: 4px 14px;
        font-size: 12px;
        color: #c9d1d9;
        margin-right: 8px;
        margin-bottom: 16px
    }

    .section-title {
        font-size: 11px;
        font-weight: 700;
        text-transform: uppercase;
        letter-spacing: .07em;
        color: #6366f1;
        margin-bottom: 14px;
        padding-bottom: 10px;
        border-bottom: 1px solid rgba(255, 255, 255, .07)
    }

    .maint-section {
        margin-bottom: 28px
    }

    .report-item {
        background: rgba(255, 255, 255, .04);
        border: 1px solid rgba(255, 255, 255, .08);
        border-radius: 14px;
        padding: 16px 18px;
        margin-bottom: 12px
    }

    .ri-header {
        display: flex;
        align-items: flex-start;
        justify-content: space-between;
        gap: 10px;
        margin-bottom: 8px
    }

    .ri-title {
        font-size: 14px;
        font-weight: 600;
        color: #f1f5f9;
        margin-bottom: 4px
    }

    .ri-meta {
        font-size: 12px;
        color: #b0bec5;
        display: flex;
        gap: 10px;
        flex-wrap: wrap
    }

    .ri-desc {
        font-size: 13px;
        color: #c9d1d9;
        margin-bottom: 12px;
        line-height: 1.6
    }

    .moderate-form {
        display: flex;
        flex-direction: column;
        gap: 8px
    }

    .radio-row {
        display: flex;
        gap: 12px;
        flex-wrap: wrap
    }

    .radio-label {
        display: flex;
        align-items: center;
        gap: 6px;
        font-size: 13px;
        color: #e2e8f0;
        cursor: pointer;
        padding: 7px 14px;
        border-radius: 10px;
        border: 1px solid rgba(255, 255, 255, .09);
        background: rgba(255, 255, 255, .04);
        transition: all .2s
    }

    .radio-label:has(input:checked) {
        border-color: rgba(99, 102, 241, .45);
        background: rgba(99, 102, 241, .12);
        color: #a5b4fc
    }

    .themed-input {
        width: 100%;
        background: rgba(15, 23, 42, .7);
        border: 1px solid rgba(148, 163, 184, .20);
        border-radius: 10px;
        color: #e2e8f0;
        padding: 9px 14px;
        font-size: 13px;
        font-family: inherit;
        outline: none;
        resize: vertical;
        box-sizing: border-box
    }

    .themed-input:focus {
        border-color: rgba(99, 102, 241, .5)
    }

    .submit-decision-btn {
        background: #fff;
        color: #0f172a;
        border: none;
        border-radius: 10px;
        padding: 9px 22px;
        font-size: 13px;
        font-weight: 700;
        cursor: pointer;
        font-family: inherit;
        align-self: flex-start;
        transition: all .2s
    }

    .submit-decision-btn:hover {
        background: #f1f5f9;
        transform: scale(1.02)
    }

    .status-badge {
        display: inline-block;
        border-radius: 20px;
        padding: 3px 10px;
        font-size: 11px;
        font-weight: 700;
        white-space: nowrap
    }

    .status-pending_cr {
        background: rgba(251, 191, 36, .12);
        color: #fbbf24;
        border: 1px solid rgba(251, 191, 36, .25)
    }

    .status-accepted {
        background: rgba(74, 222, 128, .10);
        color: #4ade80;
        border: 1px solid rgba(74, 222, 128, .22)
    }

    .status-declined {
        background: rgba(248, 113, 113, .10);
        color: #f87171;
        border: 1px solid rgba(248, 113, 113, .22)
    }

    .status-in_progress {
        background: rgba(96, 165, 250, .12);
        color: #60a5fa;
        border: 1px solid rgba(96, 165, 250, .25)
    }

    .status-resolved {
        background: rgba(163, 230, 53, .10);
        color: #a3e635;
        border: 1px solid rgba(163, 230, 53, .20)
    }

    .status-rejected {
        background: rgba(148, 163, 184, .10);
        color: #c9d1d9;
        border: 1px solid rgba(148, 163, 184, .20)
    }

    .type-mapped {
        background: rgba(251, 191, 36, .10);
        color: #fbbf24;
        border: 1px solid rgba(251, 191, 36, .20);
        border-radius: 6px;
        padding: 1px 8px;
        font-size: 11px;
        font-weight: 700
    }

    .type-other {
        background: rgba(99, 102, 241, .10);
        color: #a5b4fc;
        border: 1px solid rgba(99, 102, 241, .20);
        border-radius: 6px;
        padding: 1px 8px;
        font-size: 11px;
        font-weight: 700
    }

    .empty-state {
        color: #aab4c0;
        font-size: 13px;
        font-style: italic;
        padding: 16px 0
    }

    .pending-alert {
        display: inline-flex;
        align-items: center;
        gap: 8px;
        background: rgba(251, 191, 36, .10);
        border: 1px solid rgba(251, 191, 36, .25);
        border-radius: 12px;
        padding: 10px 16px;
        font-size: 13px;
        color: #fbbf24;
        font-weight: 600;
        margin-bottom: 16px
    }
</style>
{% endblock %}

{% block profile_details %}{% endblock %}

{% block extra_content %}
<a href="{% url 'dashboard:cr' %}" class="back-link">← Back to CR Dashboard</a>
<div class="dashboard-details">
    <h1>CR Moderation Panel</h1>
</div>

<span class="info-chip">📋 Class: {{ managed_class.class_no }}</span>
{% if assigned_classroom %}
<span class="info-chip" style="background:rgba(74,222,128,.10);border-color:rgba(74,222,128,.22);color:#4ade80;">🚪 {{ assigned_classroom.name }}</span>
{% else %}
<span class="info-chip" style="color:#fbbf24;">⚠️ No classroom assigned yet</span>
{% endif %}

{# ── Section 1: Pending — CR must act ── #}
<div class="maint-section">
    <div class="section-title">⚠️ Pending Your Decision — {{ other_pending|length }} report(s)</div>

    {% if other_pending %}
    {% if other_pending|length > 0 %}
    <div class="pending-alert">⚠️ {{ other_pending|length }} report{{ other_pending|length|pluralize }} need{{ other_pending|length|pluralize:"s," }} your decision!</div>
    {% endif %}
    {% for report in other_pending %}
    <div class="report-item">
        <div class="ri-header">
            <div>
                <div class="ri-title">
                    {% if report.issue_type == 'mapped' and report.asset %}<span class="type-mapped">ASSET</span> {{ report.asset.get_asset_type_display }} ({{ report.asset.identifier }}){% else %}<span
                        class="type-other">OTHER</span>{% endif %}
                    — {{ report.classroom.name }}
                </div>
                <div class="ri-meta">
                    <span>👤 {{ report.reported_by.full_name|default:report.reported_by.username }}</span>
                    <span>📅 {{ report.created_at|date:"d M Y, g:i A" }}</span>
                    <span>⚡ {{ report.get_criticality_display }}</span>
                </div>
            </div>
            <span class="status-badge status-{{ report.status }}">{{ report.get_status_display }}</span>
        </div>
        <div class="ri-desc">{{ report.description }}</div>
        {% if report.photo %}
        <div style="margin-bottom:10px;"><img src="{{ report.photo.url }}"
                style="max-width:200px;border-radius:10px;border:1px solid rgba(255,255,255,.10);" alt="photo"></div>
        {% endif %}
        {# Moderation form — CR accept or decline with mandatory comment #}
        <form method="POST" action="{% url 'reports:cr_submit_decision' report.id %}" class="moderate-form">
            {% csrf_token %}
            <div class="radio-row">
                <label class="radio-label"><input type="radio" name="action" value="accepted" required> ✅ Accept —
                    forward to admin</label>
                <label class="radio-label"><input type="radio" name="action" value="declined"> ❌ Decline — not a real
                    issue</label>
            </div>
            <textarea class="themed-input" name="cr_comment" rows="2"
                placeholder="Mandatory comment — min 10 characters…"></textarea>
            <button type="submit" class="submit-decision-btn">📨 Submit Decision</button>
        </form>
    </div>
    {% endfor %}
    {% else %}
    <p class="empty-state">🎉 No reports waiting for your decision right now.</p>
    {% endif %}
</div>

{# ── Section 2: Decided by CR — recent history ── #}
{% if other_decided %}
<div class="maint-section">
    <div class="section-title">📝 Your Recent Decisions ({{ other_decided|length }})</div>
    {% for report in other_decided %}
    <div class="report-item">
        <div class="ri-header">
            <div>
                <div class="ri-title">
                    {% if report.issue_type == 'mapped' and report.asset %}<span class="type-mapped">ASSET</span> {{ report.asset.get_asset_type_display }}{% else %}<span class="type-other">OTHER</span>{% endif %}
                    — {{ report.classroom.name }}
                </div>
                <div class="ri-meta">
                    <span>👤 {{ report.reported_by.full_name|default:report.reported_by.username }}</span>
                    <span>📅 {{ report.created_at|date:"d M Y" }}</span>
                </div>
            </div>
            <span class="status-badge status-{{ report.status }}">{{ report.get_status_display }}</span>
        </div>
        {% if report.cr_comment %}<div class="ri-desc" style="font-size:11px;color:#aab4c0;">Your comment: {{ report.cr_comment }}</div>{% endif %}
    </div>
    {% endfor %}
</div>
{% endif %}

{# ── Section 3: Admin-handled (resolved/in progress) ── #}
{% if mapped_reports %}
<div class="maint-section">
    <div class="section-title">🔧 Admin-Handled Reports</div>
    {% for report in mapped_reports %}
    <div class="report-item">
        <div class="ri-header">
            <div>
                <div class="ri-title">
                    {% if report.issue_type == 'mapped' and report.asset %}<span class="type-mapped">ASSET</span> {{ report.asset.get_asset_type_display }}{% else %}Other{% endif %}
                    — {{ report.classroom.name }}
                </div>
                <div class="ri-meta">
                    <span>👤 {{ report.reported_by.full_name|default:report.reported_by.username }}</span>
                    <span>📅 {{ report.created_at|date:"d M Y" }}</span>
                </div>
            </div>
            <span class="status-badge status-{{ report.status }}">{{ report.get_status_display }}</span>
        </div>
        <div class="ri-desc">{{ report.description|truncatechars:120 }}</div>
    </div>
    {% endfor %}
</div>
{% endif %}
{% endblock %}
```

---

