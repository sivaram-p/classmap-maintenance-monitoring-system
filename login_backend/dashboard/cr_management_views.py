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
        messages.success(request, f"{user.full_name or user.username} promoted as CR2 for {section.class_no}.")
    else:
        if section.cr and section.cr != user:
            old = section.cr
            old.role = UserRole.STUDENT
            old.save(update_fields=['role'])
            messages.info(request, f"Previous CR1 {old.username} demoted to Student.")
        section.cr = user
        section.save(update_fields=['cr'])
        messages.success(request, f"{user.full_name or user.username} promoted as CR1 for {section.class_no}.")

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
        messages.success(request, f"{user.full_name or user.username} added to {section.class_no}.")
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
