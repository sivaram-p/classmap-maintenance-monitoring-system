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
