from django.urls import path
from . import views

urlpatterns = [
    path('', views.home, name='home'),
    path('upload/', views.upload_file, name='upload_file'),
    path('upload/<int:file_id>/select-language/', views.select_language, name='select_language'),
    path('upload/<int:file_id>/generate/<str:language>/', views.generate_summary, name='generate_summary'),
    path('summary/<int:summary_id>/', views.summary_detail, name='summary_detail'),
    path('summary/<int:summary_id>/chat/', views.summary_chat, name='summary_chat'),
    path('summary/<int:summary_id>/chat/reply/', views.summary_chat_reply, name='summary_chat_reply'),
    path('my-summaries/', views.my_summaries, name='my_summaries'),
    path('register/', views.register, name='register'),
]
