from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.shortcuts import render
from django.utils import timezone
from django.db.models import Sum
from tracker_app.models import Expense, Salary, ActivityLog
from openai import OpenAI
import os, json

# ============================================================
# ⚙️ Initialize OpenAI Client
# ============================================================
client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))


# ============================================================
# 🧠 User Financial Summary (Detailed Context for AI)
# ============================================================
def get_user_financial_summary(user):
    """
    Returns a concise but detailed text summary of the user's
    salary, expenses, balance, and activity logs for the current month.
    """
    now = timezone.now()
    month, year = now.month, now.year

    # Totals
    total_expense = (
        Expense.objects.filter(user=user, date__month=month, date__year=year)
        .aggregate(Sum('amount'))['amount__sum']
        or 0
    )
    total_salary = (
        Salary.objects.filter(user=user, date__month=month, date__year=year)
        .aggregate(Sum('amount'))['amount__sum']
        or 0
    )
    balance = total_salary - total_expense

    # Top expense categories
    category_summary = (
        Expense.objects.filter(user=user, date__month=month, date__year=year)
        .values('description')
        .annotate(total=Sum('amount'))
        .order_by('-total')[:5]
    )
    category_text = ", ".join(
        [f"{c['description']}: ₹{c['total']}" for c in category_summary]
    ) or "No expenses logged yet."

    # Recent activity
    logs = ActivityLog.objects.filter(user=user).order_by('-timestamp')[:5]
    log_summary = "; ".join(
        [f"{log.action} ({log.timestamp.strftime('%d %b %H:%M')})" for log in logs]
    ) or "No recent activity recorded."

    # Compose final text
    summary = (
        f"Financial Summary for {user.username}:\n"
        f"- Total Income: ₹{total_salary}\n"
        f"- Total Expenses: ₹{total_expense}\n"
        f"- Remaining Balance: ₹{balance}\n"
        f"- Top Spending Categories: {category_text}\n"
        f"- Recent Activity: {log_summary}\n"
    )
    return summary


# ============================================================
# 💬 AI Chat Endpoint (Used by Floating Chat Widget)
# ============================================================
@csrf_exempt
def ai_chat(request):
    """
    Conversational endpoint that uses OpenAI to respond contextually
    about the user's personal finances, spending, or budgeting.
    """
    if request.method != "POST":
        return JsonResponse(
            {"reply": "Invalid request method. Please use POST."},
            status=405
        )

    try:
        # Parse request JSON safely
        data = json.loads(request.body or "{}")
        user_message = (data.get("message") or "").strip()
        if not user_message:
            return JsonResponse({"reply": "Please enter a message to continue."}, status=400)

        # Load context from database
        if request.user.is_authenticated:
            context = get_user_financial_summary(request.user)
        else:
            context = "Anonymous user with no financial data."

        # Query OpenAI model
        resp = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {
                    "role": "system",
                    "content": (
                        "You are a personal finance assistant integrated "
                        "into an expense tracker web app. Use the provided context "
                        "to offer helpful, personalized, and accurate financial insights. "
                        "Avoid vague suggestions and focus on clear, user-specific advice."
                    ),
                },
                {"role": "user", "content": f"User Financial Context:\n{context}"},
                {"role": "user", "content": user_message},
            ],
        )

        reply = resp.choices[0].message.content.strip()
        return JsonResponse({"reply": reply})

    except Exception as e:
        print("AI Chat Error:", e)
        return JsonResponse(
            {"reply": "⚠️ AI service error. Please try again later."},
            status=500
        )


# ============================================================
# 💡 AI Suggestions Endpoint (for “Get Suggestions” Button)
# ============================================================
@csrf_exempt
def ai_suggestions(request):
    """
    Provides personalized monthly suggestions for budgeting and savings.
    The frontend should send a POST request to /ai/suggestions/.
    """
    if request.method != "POST":
        return JsonResponse(
            {"reply": "Invalid request method. Please use POST."},
            status=405
        )

    try:
        if request.user.is_authenticated:
            context = get_user_financial_summary(request.user)
        else:
            context = "Anonymous user with no stored financial data."

        # AI prompt crafted for targeted advice
        prompt = (
            "Based on the following financial summary, analyze the user's income, "
            "expenses, and remaining balance. Provide 3–5 personalized financial "
            "suggestions in bullet points, referencing actual numbers and spending patterns. "
            "Avoid generic phrases like 'save more money' or 'reduce expenses'. Be specific.\n\n"
            f"{context}"
        )

        resp = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {"role": "system", "content": "You are a professional financial advisor AI."},
                {"role": "user", "content": prompt},
            ],
        )

        suggestion = resp.choices[0].message.content.strip()
        return JsonResponse({"reply": suggestion})

    except Exception as e:
        print("AI Suggestion Error:", e)
        return JsonResponse(
            {"reply": "⚠️ Could not generate personalized suggestions."},
            status=500
        )


# ============================================================
# 🧩 Optional: Full-Page Chat UI
# ============================================================
def chat_page(request):
    """
    Optional dedicated chat page for users who want
    a full-screen AI finance assistant experience.
    """
    return render(request, "ai_chat.html")
