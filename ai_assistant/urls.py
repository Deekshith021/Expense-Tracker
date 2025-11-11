from django.urls import path
from .views import ai_chat, ai_suggestions, chat_page  # ✅ Import directly from views

urlpatterns = [
    # 🧩 Optional: Full-page AI Chat Interface
    path('', chat_page, name='chat_page'),

    # 💬 AI Chat Endpoint (used by floating chat widget)
    path('chat/', ai_chat, name='ai_chat'),

    # 💡 AI Suggestions Endpoint (used by "Get Suggestions" button)
    path('suggestions/', ai_suggestions, name='ai_suggestions'),
]
