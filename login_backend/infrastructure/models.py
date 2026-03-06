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