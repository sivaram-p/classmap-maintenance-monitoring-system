# reports/views.py
import json
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.http import JsonResponse
from django.views.decorators.http import require_POST

from accounts.models import CustomUser, ClassSection
from infrastructure.models import Classroom, Asset
from .models import Report, ReportStatus, IssueType
from .forms import ReportSubmitForm, CRModerateForm, AdminStatusForm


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
# CR — Moderate "Other" Reports
# ─────────────────────────────────────────────────────────────────

@login_required
def cr_moderate(request):
    """
    CR sees 'Other' reports from students in their class section's assigned classroom.
    Mapped reports from the same classroom are shown read-only.
    If no classroom is assigned to the section, a warning is shown instead.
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

    students_in_class = managed_class.students.values_list('pk', flat=True)

    # Base queryset — students in this section
    reports_qs = Report.objects.filter(reported_by__in=students_in_class)

    # Further scope to the assigned classroom if one is set
    if assigned_classroom:
        reports_qs = reports_qs.filter(classroom=assigned_classroom)

    # ALL pending reports from section students — CR moderates everything
    other_pending = reports_qs.filter(
        status=ReportStatus.PENDING_CR,
    ).select_related('reported_by', 'classroom', 'asset').order_by('-created_at')

    # Previously decided — last 30
    other_decided = reports_qs.filter(
        status__in=[ReportStatus.ACCEPTED, ReportStatus.DECLINED],
    ).select_related('reported_by', 'classroom', 'asset').order_by('-created_at')[:30]

    # Resolved/rejected — for history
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
    Handles CR's Accept/Decline POST for a specific "Other" report.
    """
    if request.user.role != 'cr':
        messages.warning(request, "Access restricted.")
        return redirect('dashboard:home')

    report = get_object_or_404(
        Report, id=report_id,
        status=ReportStatus.PENDING_CR,
    )

    # Make sure this report is from a student in the CR's class (works for CR1 and CR2)
    managed_class = request.user.managed_section
    if not managed_class or report.reported_by not in managed_class.students.all():
        messages.error(request, "This report does not belong to your class section.")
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
    Priority tiers: Critical (≥80), High (50-79), Medium (20-49), Low (<20).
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

    # Priority tier counts (across unfiltered base — for the header summary)
    tier_critical = base_qs.filter(priority_score__gte=80, status__in=['pending_cr','accepted','in_progress']).count()
    tier_high     = base_qs.filter(priority_score__range=(50,79), status__in=['pending_cr','accepted','in_progress']).count()
    tier_medium   = base_qs.filter(priority_score__range=(20,49), status__in=['pending_cr','accepted','in_progress']).count()
    tier_low      = base_qs.filter(priority_score__lt=20, status__in=['pending_cr','accepted','in_progress']).count()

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
        # Tier counts
        'tier_critical': tier_critical,
        'tier_high': tier_high,
        'tier_medium': tier_medium,
        'tier_low': tier_low,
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

    tier_critical = base_qs.filter(priority_score__gte=80, status__in=['pending_cr','accepted','in_progress']).count()
    tier_high     = base_qs.filter(priority_score__range=(50,79), status__in=['pending_cr','accepted','in_progress']).count()
    tier_medium   = base_qs.filter(priority_score__range=(20,49), status__in=['pending_cr','accepted','in_progress']).count()
    tier_low      = base_qs.filter(priority_score__lt=20, status__in=['pending_cr','accepted','in_progress']).count()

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
