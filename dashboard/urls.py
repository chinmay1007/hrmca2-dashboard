from django.urls import path
from . import views

app_name = 'dashboard'

urlpatterns = [
    path('', views.dashboard_view, name='dashboard'),
    path('predict/', views.prediction_view, name='prediction'),
    path('add-employee/', views.add_employee_view, name='add_employee'),
    path('api/predict/', views.predict_api_view, name='predict_api'),
    path('api/update-employee/', views.api_update_employee, name='update_employee'),
    path('api/add-employee/', views.api_add_employee, name='api_add_employee'),
    path('api/ai-insights/', views.api_ai_insights, name='ai_insights'),
    path('api/chart-data/', views.api_chart_data, name='chart_data'),
]
