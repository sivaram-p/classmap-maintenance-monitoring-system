# reports/admin.py
from django.contrib import admin
from django.utils.html import format_html
from .models import Report


@admin.register(Report)
class ReportAdmin(admin.ModelAdmin):
    list_display = (
        'id', 'get_reporter', 'classroom', 'asset',
        'issue_type', 'get_criticality_badge', 'get_status_badge',
        'priority_score', 'created_at',
    )
    list_filter = ('status', 'criticality', 'issue_type', 'classroom__floor__building')
    search_fields = (
        'reported_by__username', 'reported_by__full_name',
        'reported_by__email', 'classroom__name', 'description',
    )
    readonly_fields = ('priority_score', 'created_at', 'updated_at')
    ordering = ('-priority_score', '-created_at')
    list_select_related = ('reported_by', 'classroom', 'classroom__floor',
                           'classroom__floor__building', 'asset')
    list_per_page = 30

    fieldsets = (
        ('Report Info', {
            'fields': ('reported_by', 'classroom', 'asset', 'issue_type', 'description', 'photo')
        }),
        ('Status & Priority', {
            'fields': ('criticality', 'status', 'priority_score')
        }),
        ('CR Response', {
            'fields': ('cr_comment',)
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )

    STATUS_COLORS = {
        'pending_cr':   ('#fbbf24', '#1c1400'),
        'accepted':     ('#4ade80', '#052e16'),
        'declined':     ('#f87171', '#1f0000'),
        'in_progress':  ('#60a5fa', '#0c1a2e'),
        'resolved':     ('#a3e635', '#1a2e05'),
        'closed':       ('#94a3b8', '#0f172a'),
    }
    CRIT_COLORS = {
        'low':    ('#bbf7d0', '#052e16'),
        'medium': ('#fef08a', '#1c1100'),
        'high':   ('#fca5a5', '#1c0000'),
    }

    @admin.display(description='Reporter', ordering='reported_by__username')
    def get_reporter(self, obj):
        u = obj.reported_by
        name = u.full_name or '—'
        return format_html(
            '<strong>{}</strong><br><small style="color:#64748b">{}</small>',
            u.username, name
        )

    @admin.display(description='Criticality', ordering='criticality')
    def get_criticality_badge(self, obj):
        bg, fg = self.CRIT_COLORS.get(obj.criticality, ('#e2e8f0', '#0f172a'))
        return format_html(
            '<span style="background:{};color:{};border-radius:8px;padding:2px 10px;font-size:12px;font-weight:700">{}</span>',
            bg, fg, obj.get_criticality_display()
        )

    @admin.display(description='Status', ordering='status')
    def get_status_badge(self, obj):
        bg, fg = self.STATUS_COLORS.get(obj.status, ('#e2e8f0', '#0f172a'))
        return format_html(
            '<span style="background:{};color:{};border-radius:8px;padding:2px 10px;font-size:12px;font-weight:700">{}</span>',
            bg, fg, obj.get_status_display()
        )
