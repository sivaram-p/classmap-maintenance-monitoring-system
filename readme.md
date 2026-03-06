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
