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