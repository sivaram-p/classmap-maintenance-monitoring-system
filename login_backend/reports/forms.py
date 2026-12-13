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
