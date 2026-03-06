# dashboard/urls.py
from django.urls import path
from . import views
from . import cr_management_views as cr_views

app_name = 'dashboard'

urlpatterns = [
    # Core dashboards
    path('', views.dashboard_redirect, name='home'),
    path('student/', views.student_dashboard, name='student'),
    path('cr/', views.cr_dashboard, name='cr'),
    path('cr/students/', views.cr_students, name='cr_students'),
    path('cr/students/add/', views.cr_add_student, name='cr_add_student'),
    path('cr/students/remove/<str:username>/', views.cr_remove_student, name='cr_remove_student'),
    path('maintenance/', views.maintenance_dashboard, name='maintenance'),

    # CR & Class Section Management — main picker list
    path('cr-management/', cr_views.cr_management, name='cr_management'),
    path('cr-management/create-section/', cr_views.create_class_section, name='create_class_section'),

    # Section detail (edit one section)
    path('cr-management/<int:section_id>/', cr_views.cr_section_detail, name='cr_section_detail'),
    path('cr-management/<int:section_id>/assign-classroom/', cr_views.assign_classroom_to_section, name='assign_classroom_to_section'),

    # User actions
    path('cr-management/promote/<str:username>/', cr_views.promote_to_cr, name='promote_to_cr'),
    path('cr-management/demote/<str:username>/', cr_views.demote_from_cr, name='demote_from_cr'),
    path('cr-management/add-student/<int:section_id>/', cr_views.add_student_to_section, name='add_student_to_section'),
    path('cr-management/remove-student/<str:username>/', cr_views.remove_student_from_section, name='remove_student_from_section'),
    path('cr-management/delete-section/<int:section_id>/', cr_views.delete_class_section, name='delete_class_section'),
]