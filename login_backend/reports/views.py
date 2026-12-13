# reports/views.py
import json
import calendar
from datetime import datetime, timedelta, timezone as dt_timezone
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.http import JsonResponse
from django.views.decorators.http import require_POST
from django.utils import timezone
from urllib.parse import urlencode
from django.db.models import Q

from accounts.models import CustomUser, ClassSection
from infrastructure.models import Classroom, Asset
from .models import Report, ReportStatus, IssueType, calculate_priority_score
from .forms import ReportSubmitForm, CRModerateForm, AdminStatusForm, ReportEditForm


def _month_window_utc(year, month):
    """
    Return [start_utc, end_utc) for a given local month.
    Uses project timezone for boundaries so month/year semantics match UI.
    """
    tz = timezone.get_current_timezone()
    start_local = timezone.make_aware(datetime(year, month, 1), tz)
    if month == 12:
        end_local = timezone.make_aware(datetime(year + 1, 1, 1), tz)
    else:
        end_local = timezone.make_aware(datetime(year, month + 1, 1), tz)
    return start_local.astimezone(dt_timezone.utc), end_local.astimezone(dt_timezone.utc)


def _period_filter_q(years, months):
    """
    Build a timezone-safe OR Q filter for selected years/months.
    Avoids DB EXTRACT(year/month), which can fail under some MySQL timezone setups.
    """
    q = Q()
    if not years:
        return q

    if months:
        for y in years:
            for m in months:
                start_utc, end_utc = _month_window_utc(y, m)
                q |= Q(created_at__gte=start_utc, created_at__lt=end_utc)
        return q

    # All months in selected years
    for y in years:
        start_utc, _ = _month_window_utc(y, 1)
        _, end_utc = _month_window_utc(y, 12)
        q |= Q(created_at__gte=start_utc, created_at__lt=end_utc)
    return q


def _period_bounds_utc(years, months):
    """
    Return (start_utc, end_utc) for selected years/months.
    The end value is exclusive.
    """
    if not years:
        return None, None

    windows = []
    if months:
        for y in years:
            for m in months:
                windows.append(_month_window_utc(y, m))
    else:
        for y in years:
            start_utc, _ = _month_window_utc(y, 1)
            _, end_utc = _month_window_utc(y, 12)
            windows.append((start_utc, end_utc))

    if not windows:
        return None, None
    start_utc = min(w[0] for w in windows)
    end_utc = max(w[1] for w in windows)
    return start_utc, end_utc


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
    selected_months_raw = [m.strip() for m in request.GET.getlist('dist_months') if m.strip()]
    selected_years_raw = [y.strip() for y in request.GET.getlist('dist_years') if y.strip()]
    has_explicit_dist_filters = ('dist_years' in request.GET) or ('dist_months' in request.GET)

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

    # Status distribution period filters (default: current month of current year)
    available_years = sorted(
        {dt.year for dt in base_qs.values_list('created_at', flat=True) if dt},
        reverse=True
    )
    latest_report = base_qs.order_by('-created_at').values('created_at').first()
    if latest_report and latest_report.get('created_at'):
        latest_dt = timezone.localtime(latest_report['created_at'])
        default_year = latest_dt.year
        default_month = latest_dt.month
    else:
        now = timezone.localtime()
        default_year = now.year
        default_month = now.month

    valid_years = {str(y) for y in available_years}
    selected_years = [y for y in selected_years_raw if y in valid_years]
    if not selected_years:
        fallback_year = str(default_year) if str(default_year) in valid_years else (str(available_years[0]) if available_years else str(default_year))
        selected_years = [fallback_year]

    valid_month_values = {str(i) for i in range(1, 13)}
    selected_months = []
    for month_val in selected_months_raw:
        if month_val in valid_month_values and month_val not in selected_months:
            selected_months.append(month_val)

    # If multiple years are selected, month filter is disabled by design (all 12 months).
    if len(selected_years) > 1:
        selected_months = []
    elif not selected_months and not selected_months_raw and not has_explicit_dist_filters:
        # First load default: latest month that has reports.
        selected_months = [str(default_month)]

    selected_years_int = [int(y) for y in selected_years]
    selected_months_int = [int(m) for m in selected_months]
    dist_qs = base_qs.filter(_period_filter_q(selected_years_int, selected_months_int))

    # Status distribution counts for the status chart (respects selected period)
    status_counts = {
        'pending':     dist_qs.filter(status='pending_cr').count(),
        'accepted':    dist_qs.filter(status='accepted').count(),
        'in_progress': dist_qs.filter(status='in_progress').count(),
        'resolved':    dist_qs.filter(status='resolved').count(),
        'declined':    dist_qs.filter(status='declined').count(),
        'rejected':    dist_qs.filter(status='rejected').count(),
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

    dist_params = [('dist_years', y) for y in selected_years]
    for m in selected_months:
        dist_params.append(('dist_months', m))
    dist_querystring = urlencode(dist_params, doseq=True)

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
        # Status distribution period controls
        'dist_months': selected_months,
        'dist_years': selected_years,
        'available_years': available_years,
        'month_options': [{'value': str(i), 'label': calendar.month_name[i]} for i in range(1, 13)],
        'dist_querystring': dist_querystring,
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
    selected_months_raw = [m.strip() for m in request.GET.getlist('dist_months') if m.strip()]
    selected_years_raw = [y.strip() for y in request.GET.getlist('dist_years') if y.strip()]
    has_explicit_dist_filters = ('dist_years' in request.GET) or ('dist_months' in request.GET)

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

    # Apply period filter for PDF metrics and list.
    available_years = sorted(
        {dt.year for dt in base_qs.values_list('created_at', flat=True) if dt},
        reverse=True
    )
    latest_report = base_qs.order_by('-created_at').values('created_at').first()
    if latest_report and latest_report.get('created_at'):
        latest_dt = timezone.localtime(latest_report['created_at'])
        default_year = latest_dt.year
        default_month = latest_dt.month
    else:
        now = timezone.localtime()
        default_year = now.year
        default_month = now.month
    valid_years = {str(y) for y in available_years}
    selected_years = [y for y in selected_years_raw if y in valid_years]
    if not selected_years:
        fallback_year = str(default_year) if str(default_year) in valid_years else (str(available_years[0]) if available_years else str(default_year))
        selected_years = [fallback_year]

    valid_month_values = {str(i) for i in range(1, 13)}
    selected_months = []
    for month_val in selected_months_raw:
        if month_val in valid_month_values and month_val not in selected_months:
            selected_months.append(month_val)

    if len(selected_years) > 1:
        selected_months = []
    elif not selected_months and not selected_months_raw and not has_explicit_dist_filters:
        selected_months = [str(default_month)]

    selected_years_int = [int(y) for y in selected_years]
    selected_months_int = [int(m) for m in selected_months]
    period_start_utc, period_end_utc = _period_bounds_utc(selected_years_int, selected_months_int)
    reports = reports.filter(_period_filter_q(selected_years_int, selected_months_int))

    reports = reports.select_related(
        'reported_by', 'classroom', 'classroom__floor',
        'classroom__floor__building', 'asset'
    ).order_by('-priority_score', '-created_at')

    ACTIVE2 = ['pending_cr', 'accepted', 'in_progress']
    scoped_base_qs = base_qs.filter(_period_filter_q(selected_years_int, selected_months_int))
    tier_critical = scoped_base_qs.filter(priority_score__gte=20, status__in=ACTIVE2).count()
    tier_high     = scoped_base_qs.filter(priority_score__range=(12, 19), status__in=ACTIVE2).count()
    tier_medium   = scoped_base_qs.filter(priority_score__range=(6, 11), status__in=ACTIVE2).count()
    tier_low      = scoped_base_qs.filter(priority_score__lt=6, status__in=ACTIVE2).count()

    classroom_ids = list(all_classrooms_qs.values_list('id', flat=True))
    asset_base_qs = Asset.objects.filter(classroom__in=classroom_ids)

    active_statuses = ['pending_cr', 'accepted', 'in_progress']
    terminal_statuses = ['resolved', 'declined', 'rejected']

    def faulty_assets_at(point_utc):
        """
        Snapshot faulty assets at a point in time.
        Asset is faulty if a report existed by that time and had not yet reached
        terminal status by that time.
        """
        if not point_utc:
            return 0

        active_q = Q(
            classroom__in=classroom_ids,
            asset__isnull=False,
            asset__created_at__lte=point_utc,
            created_at__lte=point_utc,
            status__in=active_statuses,
        )
        # Terminal now, but transitioned after the snapshot => it was still active then.
        terminal_after_point_q = Q(
            classroom__in=classroom_ids,
            asset__isnull=False,
            asset__created_at__lte=point_utc,
            created_at__lte=point_utc,
            status__in=terminal_statuses,
            updated_at__gt=point_utc,
        )
        return Report.objects.filter(active_q | terminal_after_point_q).values_list('asset_id', flat=True).distinct().count()

    # Start snapshot = exact period start (assets that existed before period starts).
    total_assets_start = asset_base_qs.filter(created_at__lt=period_start_utc).count() if period_start_utc else 0
    faulty_assets_start = faulty_assets_at(period_start_utc)
    healthy_assets_start = max(total_assets_start - faulty_assets_start, 0)

    # End snapshot = just before exclusive end boundary.
    if period_end_utc:
        period_end_snapshot = period_end_utc - timedelta(microseconds=1)
    else:
        period_end_snapshot = timezone.now()
    total_assets_end = asset_base_qs.filter(created_at__lte=period_end_snapshot).count() if period_end_snapshot else 0
    faulty_assets_end = faulty_assets_at(period_end_snapshot)
    healthy_assets_end = max(total_assets_end - faulty_assets_end, 0)
    new_assets_added = asset_base_qs.filter(
        created_at__gte=period_start_utc,
        created_at__lt=period_end_utc,
    ).count() if period_start_utc and period_end_utc else 0

    context = {
        'user': request.user,
        'reports': reports,
        'tier_critical': tier_critical,
        'tier_high':     tier_high,
        'tier_medium':   tier_medium,
        'tier_low':      tier_low,
        'total_assets': total_assets_end,
        'total_assets_start': total_assets_start,
        'total_assets_end': total_assets_end,
        'healthy_assets_start': healthy_assets_start,
        'faulty_assets_start': faulty_assets_start,
        'healthy_assets_end': healthy_assets_end,
        'faulty_assets_end': faulty_assets_end,
        'new_assets_added': new_assets_added,
        'period_years': ', '.join(selected_years),
        'period_months': ', '.join([calendar.month_name[int(m)] for m in selected_months]) if selected_months else 'All 12 Months',
        # PDF start summary: total incoming by criticality + resolved vs not resolved
        'incoming_high': reports.filter(criticality='high').count(),
        'incoming_medium': reports.filter(criticality='medium').count(),
        'incoming_low': reports.filter(criticality='low').count(),
        'incoming_resolved': reports.filter(status='resolved').count(),
        'incoming_not_resolved': reports.exclude(status='resolved').count(),
        # PDF end summary: currently left (active) by criticality + resolved count
        'left_high': reports.filter(criticality='high', status__in=['pending_cr', 'accepted', 'in_progress']).count(),
        'left_medium': reports.filter(criticality='medium', status__in=['pending_cr', 'accepted', 'in_progress']).count(),
        'left_low': reports.filter(criticality='low', status__in=['pending_cr', 'accepted', 'in_progress']).count(),
        'left_resolved': reports.filter(status='resolved').count(),
        # Final overview counts
        'final_resolved': reports.filter(status='resolved').count(),
        'final_not_resolved': reports.filter(status__in=['accepted', 'in_progress', 'declined']).count(),
        'final_pending_cr': reports.filter(status='pending_cr').count(),
        'final_rejected': reports.filter(status='rejected').count(),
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

    new_admin = get_object_or_404(CustomUser, username=new_admin_id, role='maintenance')
    old_admin = classroom.assigned_admin
    classroom.assigned_admin = new_admin
    classroom.save(update_fields=['assigned_admin'])
    messages.success(
        request,
        f"{classroom.name} transferred from {old_admin.username if old_admin else '—'} → {new_admin.username}."
    )
    return redirect('dashboard:maintenance')
