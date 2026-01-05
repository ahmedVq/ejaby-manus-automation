"""
URL Configuration for Price Engine Web Interface
"""
from django.urls import path
from . import views

app_name = 'web'

urlpatterns = [
    path('', views.index, name='index'),
    path('upload/', views.upload_and_process, name='upload'),
    path('download/<str:filename>', views.download_file, name='download'),
]

