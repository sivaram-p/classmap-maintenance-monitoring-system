from django.urls import path
from . import views

app_name = 'infrastructure'

urlpatterns = [
    path('edit/<int:classroom_id>/', views.map_editor, name='map_editor'),
    path('save/<int:classroom_id>/', views.save_map, name='save_map'),
    path('assets/<int:classroom_id>/', views.get_classroom_assets, name='get_assets'),
    path('create-building/', views.create_building, name='create_building'),
    path('create-floor/', views.create_floor, name='create_floor'),
    path('create-classroom/', views.create_classroom, name='create_classroom'),
]