from django.contrib import admin
from django.urls import path, include
from django.shortcuts import redirect
from tracker_app.admin import admin_site  # ✅ Custom admin site
from ai_assistant.views import ai_suggestions  # ✅ Import this if you want direct access to suggestions endpoint

urlpatterns = [
    # ✅ Custom Admin Panel
    path('admin/', admin_site.urls),

    # ✅ Root Redirect (Login Page)
    path('', lambda request: redirect('login')),

    # ✅ Expense Tracker Core Routes
    path('', include('tracker_app.urls')),

    # ✅ AI Assistant Routes (Chat + Suggestions)
    path('ai/', include('ai_assistant.urls')),

    # ✅ Optional: Direct endpoint for /suggestions/
    # This allows frontend to call /suggestions/ directly
    path('suggestions/', ai_suggestions, name='ai_suggestions'),
]
