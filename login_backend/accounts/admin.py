# accounts/admin.py
from django.contrib import admin
from django.utils.html import format_html
from .models import CustomUser, ClassSection, AdminSecretCode


@admin.register(CustomUser)
class CustomUserAdmin(admin.ModelAdmin):
    list_display = ('username', 'full_name', 'email', 'role', 'class_section', 'department', 'is_email_verified', 'date_joined')
    list_filter  = ('role', 'department', 'is_email_verified')
    search_fields = ('username', 'email', 'full_name')
    ordering = ('role', 'username')
    list_select_related = ('class_section',)


@admin.register(ClassSection)
class ClassSectionAdmin(admin.ModelAdmin):
    list_display  = ('class_no', 'get_cr1', 'get_cr2', 'assigned_classroom', 'student_count', 'is_active', 'created_at')
    list_filter   = ('is_active',)
    search_fields = ('class_no', 'cr__username', 'cr2__username', 'assigned_classroom__name')
    list_select_related = ('cr', 'cr2', 'assigned_classroom', 'assigned_classroom__floor', 'assigned_classroom__floor__building')
    raw_id_fields = ('cr', 'cr2', 'assigned_classroom')

    @admin.display(description='CR 1')
    def get_cr1(self, obj):
        if obj.cr:
            return format_html('<span style="color:#4ade80;font-weight:600">{}</span>', obj.cr.username)
        return format_html('<span style="color:#475569">—</span>')

    @admin.display(description='CR 2')
    def get_cr2(self, obj):
        if obj.cr2:
            return format_html('<span style="color:#93c5fd;font-weight:600">{}</span>', obj.cr2.username)
        return format_html('<span style="color:#475569">—</span>')

    @admin.display(description='Students')
    def student_count(self, obj):
        return obj.students.count()


@admin.register(AdminSecretCode)
class AdminSecretCodeAdmin(admin.ModelAdmin):
    list_display  = ('code', 'is_used', 'used_by', 'used_at', 'created_at')
    list_filter   = ('is_used',)
    search_fields = ('code', 'used_by__username')
    readonly_fields = ('used_by', 'used_at')