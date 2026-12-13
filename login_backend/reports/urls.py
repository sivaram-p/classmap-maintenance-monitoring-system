# reports/urls.py
from django.urls import path
from . import views

app_name = 'reports'

urlpatterns = [
    # Student flow
    path('select-classroom/',                             views.select_classroom,   name='select_classroom'),
    path('classroom/<int:classroom_id>/map/',             views.classroom_map_view, name='classroom_map'),
    path('submit/<int:classroom_id>/',                    views.submit_report,      name='submit_report'),
    path('submit/<int:classroom_id>/<int:asset_id>/',     views.submit_report,      name='submit_report_asset'),
    path('my-reports/',                                   views.my_reports,         name='my_reports'),
    path('my-reports/<int:report_id>/edit/',              views.edit_report,        name='edit_report'),
    path('my-reports/<int:report_id>/delete/',            views.delete_report,      name='delete_report'),

    # CR flow
    path('cr/moderate/',                                  views.cr_moderate,        name='cr_moderate'),
    path('cr/decide/<int:report_id>/',                    views.cr_submit_decision, name='cr_submit_decision'),

    path('admin/all/',                                    views.admin_reports,       name='admin_reports'),
    path('admin/pdf/',                                    views.admin_report_pdf,    name='admin_report_pdf'),
    path('admin/update-status/<int:report_id>/',          views.admin_update_status, name='admin_update_status'),
    path('admin/transfer-classroom/<int:classroom_id>/',  views.transfer_classroom,  name='transfer_classroom'),
]
