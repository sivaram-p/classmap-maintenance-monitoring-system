# infrastructure/admin.py
from django.contrib import admin
from django.utils.html import format_html
from .models import Building, Floor, Classroom, Asset


class AssetInline(admin.TabularInline):
    """Show assets compactly inside a Classroom page."""
    model = Asset
    extra = 0
    fields = ('asset_type', 'identifier', 'position_x', 'position_y', 'width', 'height', 'rotation', 'is_active')
    readonly_fields = ('identifier',)
    ordering = ('asset_type', 'identifier')
    show_change_link = True
    can_delete = True


@admin.register(Building)
class BuildingAdmin(admin.ModelAdmin):
    list_display = ('name', 'short_code', 'floor_count', 'created_at')
    search_fields = ('name', 'short_code')
    readonly_fields = ('created_at', 'updated_at')
    fieldsets = (
        (None, {'fields': ('name', 'short_code', 'description')}),
        ('Timestamps', {'fields': ('created_at', 'updated_at'), 'classes': ('collapse',)}),
    )

    @admin.display(description='Floors')
    def floor_count(self, obj):
        return obj.floors.count()


@admin.register(Floor)
class FloorAdmin(admin.ModelAdmin):
    list_display = ('number', 'building', 'classroom_count', 'created_at')
    list_filter = ('building',)
    search_fields = ('number', 'building__name')
    readonly_fields = ('created_at',)

    @admin.display(description='Classrooms')
    def classroom_count(self, obj):
        return obj.classrooms.count()


@admin.register(Classroom)
class ClassroomAdmin(admin.ModelAdmin):
    list_display = ('name', 'floor', 'assigned_admin', 'is_exam_hall', 'capacity', 'asset_count', 'id')
    list_filter = ('floor__building', 'is_exam_hall', 'assigned_admin')
    search_fields = ('name', 'floor__number', 'assigned_admin__username')
    raw_id_fields = ('assigned_admin',)
    readonly_fields = ('created_at', 'updated_at')
    inlines = [AssetInline]

    @admin.display(description='Assets')
    def asset_count(self, obj):
        count = obj.assets.count()
        return format_html('<span style="color: {}; font-weight:600">{}</span>',
                           '#4ade80' if count > 0 else '#64748b', count)


@admin.register(Asset)
class AssetAdmin(admin.ModelAdmin):
    list_display = ('identifier', 'colored_type', 'classroom', 'building_name', 'is_active')
    list_filter = (
        ('classroom__floor__building', admin.RelatedOnlyFieldListFilter),
        ('classroom', admin.RelatedOnlyFieldListFilter),
        'asset_type', 'is_active',
    )
    list_select_related = ('classroom', 'classroom__floor', 'classroom__floor__building')
    search_fields = ('identifier', 'classroom__name', 'description')
    readonly_fields = ('identifier', 'created_at')
    list_per_page = 40
    list_display_links = ('identifier', 'colored_type')

    fieldsets = (
        ('Asset Identity', {'fields': ('classroom', 'asset_type', 'identifier', 'description', 'is_active')}),
        ('Map Position', {'fields': (('position_x', 'position_y'), ('width', 'height', 'rotation'))}),
        ('Timestamps', {'fields': ('created_at',), 'classes': ('collapse',)}),
    )

    TYPE_COLORS = {
        'fan': '#bfdbfe', 'light': '#fef08a', 'board': '#bbf7d0',
        'projector': '#fed7aa', 'clock': '#fbcfe8', 'switch': '#d6d3d1',
        'door': '#c4b5a5', 'window': '#bae6fd', 'ac': '#99f6e4',
        'chair': '#e9d5ff', 'other': '#f1f5f9',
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