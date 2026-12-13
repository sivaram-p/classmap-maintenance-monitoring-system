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