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