from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.models import User
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.views.decorators.http import require_POST
from django.http import JsonResponse
from django.utils import timezone
from django.db.models import Sum
from django.db import transaction, DatabaseError
from datetime import timedelta
from django.conf import settings
from django.core.mail import send_mail
from collections import defaultdict
from openai import OpenAI
import os

# Import your models
from .models import Expense, Routine, FuturePlan, Salary, FixedExpense, ActivityLog
from tracker_app.utils import get_user_financial_summary

# Initialize OpenAI client
client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))


# -----------------------------------
# 🧩 USER AUTHENTICATION VIEWS
# -----------------------------------

def signup(request):
    if request.method == 'POST':
        username = request.POST['username']
        password = request.POST['password']
        if User.objects.filter(username=username).exists():
            messages.error(request, 'Username already exists. Please choose another one.')
            return render(request, 'signup.html')

        user = User.objects.create_user(username=username, password=password)
        messages.success(request, 'Signup successful! You can now log in.')
        return redirect('login')

    return render(request, 'signup.html')


def user_login(request):
    if request.method == 'POST':
        username = request.POST.get('username')
        password = request.POST.get('password')
        user = authenticate(request, username=username, password=password)

        if user is not None:
            try:
                with transaction.atomic():
                    login(request, user)
                messages.success(request, 'Login successful!')
                return redirect('home')
            except DatabaseError as e:
                messages.error(request, 'Login failed due to a database error. Please try again.')
                print("Database Error:", e)
        else:
            messages.error(request, 'Invalid username or password.')

    return render(request, 'login.html')


@login_required
def home(request):
    suggestion = ""
    if request.user.is_authenticated:
        summary = get_user_financial_summary(request.user)
        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {"role": "system", "content": "You are a financial assistant analyzing user expenses and providing practical insights."},
                {"role": "user", "content": summary}
            ]
        )
        suggestion = response.choices[0].message.content

    return render(request, 'home.html', {'suggestion': suggestion})


@require_POST
def user_logout(request):
    if request.user.is_authenticated:
        logout(request)
        messages.success(request, 'You have been logged out.')
    return redirect('login')


# -----------------------------------
# 🧾 EXPENSE MANAGEMENT
# -----------------------------------

def expense(request):
    if request.method == 'POST':
        amount = float(request.POST['amount'])
        description = request.POST['description']
        payment_method = request.POST['payment_method']
        date = request.POST['date']
        borrowed = request.POST.get('borrowed') == 'on'

        Expense.objects.create(
            user=request.user,
            amount=amount,
            description=description,
            payment_method=payment_method,
            date=date,
            borrowed=borrowed
        )
        ActivityLog.objects.create(
            user=request.user,
            action="Added new expense",
            details=f"Amount: ₹{amount}, Description: {description}, Method: {payment_method}"
        )
        messages.success(request, 'Expense added successfully!')
        return redirect('expense')

    expenses = Expense.objects.filter(user=request.user).order_by('date')
    total_amount = sum(exp.amount for exp in expenses)
    # New: all-time totals for the header net worth
    total_income_all_time = Salary.objects.filter(user=request.user).aggregate(
        total=Sum('amount')
    )['total'] or 0

    net_worth = total_income_all_time - total_amount

    expenses_by_month = defaultdict(list)
    for exp in expenses:
        key = exp.date.strftime('%B %Y')
        expenses_by_month[key].append(exp)
        now = timezone.now()

    totals_by_month = []
    for month_str, month_expenses in expenses_by_month.items():
        total = sum(exp.amount for exp in month_expenses)
        salary = Salary.objects.filter(
            user=request.user,
            date__month=now.month,
            date__year=now.year
        ).aggregate(Sum('amount'))['amount__sum'] or 0
        remaining = salary - total
        totals_by_month.append((month_str, month_expenses, total, salary, remaining))

    totals_by_month.sort(key=lambda x: x[1][0].date, reverse=True)

    return render(request, 'expense.html', {
        'expenses': expenses,
        'total_amount': total_amount,
        'net_worth': net_worth,
        'totals_by_month': totals_by_month,
        'salaries': Salary.objects.filter(user=request.user)
    })


def get_expense_data(request, id):
    expense = get_object_or_404(Expense, id=id, user=request.user)
    data = {
        'id': expense.id,
        'amount': expense.amount,
        'description': expense.description,
        'payment_method': expense.payment_method,
        'date': expense.date.strftime('%Y-%m-%d'),
        'borrowed': expense.borrowed,
    }
    return JsonResponse(data)


def update_expense_ajax(request):
    if request.method == 'POST':
        expense_id = request.POST['id']
        expense = get_object_or_404(Expense, id=expense_id, user=request.user)
        expense.amount = request.POST['amount']
        expense.description = request.POST['description']
        expense.payment_method = request.POST['payment_method']
        expense.date = request.POST['date']
        expense.borrowed = 'borrowed' in request.POST
        expense.save()
        ActivityLog.objects.create(
            user=request.user,
            action="Updated expense",
            details=f"Expense ID: {expense_id}, New amount: ₹{expense.amount}"
        )
        total_amount = Expense.objects.filter(user=request.user).aggregate(Sum('amount'))['amount__sum'] or 0
        current_month_salary = Salary.objects.filter(
            user=request.user,
            date__month=timezone.now().month,
            date__year=timezone.now().year
        ).aggregate(Sum('amount'))['amount__sum'] or 0
        net_worth = current_month_salary - total_amount

        return JsonResponse({'success': True, 'total_amount': total_amount, 'net_worth': net_worth})
    return JsonResponse({'success': False})


def delete_expense(request, id):
    expense = get_object_or_404(Expense, id=id, user=request.user)
    ActivityLog.objects.create(
        user=request.user,
        action="Deleted expense",
        details=f"Deleted expense ID: {id}, Description: {expense.description}"
    )
    expense.delete()
    messages.success(request, 'Expense deleted successfully!')
    return redirect('expense')


def edit_expense(request, id):
    expense = get_object_or_404(Expense, id=id, user=request.user)

    if request.method == 'POST':
        expense.amount = request.POST['amount']
        expense.description = request.POST['description']
        expense.payment_method = request.POST['payment_method']
        expense.date = request.POST['date']
        expense.borrowed = request.POST.get('borrowed', False)
        expense.save()
        messages.success(request, 'Expense updated successfully!')
        return redirect('expense')

    return render(request, 'edit_expense.html', {'expense': expense})


# -----------------------------------
# 💰 SALARY MANAGEMENT
# -----------------------------------
from django.views.decorators.csrf import csrf_exempt
from django.contrib.auth.decorators import login_required
from django.db.models import Sum
from datetime import datetime
from django.http import JsonResponse
from .models import Salary, Expense

@csrf_exempt
@login_required
def add_salary(request):
    if request.method == "POST":
        try:
            amount = float(request.POST.get("amount", 0))
            date_str = request.POST.get("date")
            date = datetime.strptime(date_str, "%Y-%m-%d").date() if date_str else datetime.now().date()

            Salary.objects.create(user=request.user, amount=amount, date=date)

            # ✅ Recalculate ALL-TIME totals (not just current month)
            total_income = Salary.objects.filter(user=request.user).aggregate(total=Sum("amount"))["total"] or 0
            total_expenses = Expense.objects.filter(user=request.user).aggregate(total=Sum("amount"))["total"] or 0
            net_worth = total_income - total_expenses

            return JsonResponse({
                "success": True,
                "message": "Salary added successfully",
                "net_worth": net_worth,
                "total_income": total_income,
                "total_expenses": total_expenses,
            })
        except Exception as e:
            return JsonResponse({"success": False, "error": str(e)})
    return JsonResponse({"success": False, "message": "Invalid request method"})


def delete_salary(request, id):
    salary = get_object_or_404(Salary, id=id, user=request.user)
    ActivityLog.objects.create(
        user=request.user,
        action="Deleted salary",
        details=f"Deleted salary ID: {id}"
    )
    salary.delete()
    messages.success(request, 'Salary deleted successfully!')
    return redirect('expense')


def get_salary_data(request, id):
    salary = get_object_or_404(Salary, id=id, user=request.user)
    data = {'id': salary.id, 'amount': salary.amount, 'date': salary.date.strftime('%Y-%m-%d')}
    return JsonResponse(data)


def update_salary_ajax(request):
    if request.method == 'POST':
        salary_id = request.POST['id']
        salary = get_object_or_404(Salary, id=salary_id, user=request.user)
        salary.amount = request.POST['amount']
        salary.date = request.POST['date']
        salary.save()
        ActivityLog.objects.create(
            user=request.user,
            action="Updated salary",
            details=f"Salary ID: {salary_id}, New amount: ₹{salary.amount}"
        )
        messages.success(request, 'Salary updated successfully!')
        return redirect('expense')
    return JsonResponse({'success': False})


# -----------------------------------
# 📅 ROUTINES & FUTURE PLANS
# -----------------------------------

from datetime import timedelta
from django.utils import timezone
from django.db.models import F, ExpressionWrapper, DurationField

from django.shortcuts import render
from django.http import JsonResponse
from django.contrib.auth.decorators import login_required
from django.views.decorators.csrf import csrf_exempt
from django.utils import timezone
from datetime import datetime, timedelta
from .models import Routine
import json


from django.shortcuts import render
from django.http import JsonResponse
from django.contrib.auth.decorators import login_required
from django.views.decorators.csrf import csrf_exempt
from django.utils import timezone
from datetime import datetime, timedelta
from .models import Routine
import json


@login_required
@csrf_exempt
def routine(request):
    user = request.user
    # ✅ Local timezone date
    today = timezone.localtime(timezone.now()).date()

    # --- Save routine ---
    if request.method == "POST":
        try:
            activity = request.POST.get("activity")
            start_time = request.POST.get("start_time")
            end_time = request.POST.get("end_time")
            notes = request.POST.get("notes", "")
            date_str = request.POST.get("date")

            # ✅ Default to today (local time)
            if not date_str:
                date = today
            else:
                date = datetime.strptime(date_str, "%Y-%m-%d").date()

            start_obj = datetime.strptime(start_time, "%H:%M")
            end_obj = datetime.strptime(end_time, "%H:%M")
            duration = (end_obj - start_obj).seconds / 3600

            rid = request.POST.get("routine_id")

            if rid:
                routine = Routine.objects.get(id=rid, user=user)
                routine.activity = activity
                routine.start_time = start_time
                routine.end_time = end_time
                routine.duration = duration
                routine.notes = notes
                routine.date = date
                routine.save()
            else:
                Routine.objects.create(
                    user=user,
                    activity=activity,
                    start_time=start_time,
                    end_time=end_time,
                    duration=duration,
                    notes=notes,
                    date=date
                )

            return JsonResponse({"success": True, "message": "Routine saved successfully!"})

        except Exception as e:
            print("Routine Save Error:", e)
            return JsonResponse({"success": False, "error": str(e)})

    # --- Fetch All Routines ---
    routines = Routine.objects.filter(user=user).order_by("-date", "-start_time")

    # ✅ Filter today's routines correctly (by local date)
    today_routines = routines.filter(date=today)

    routine_summary = {
        "labels": [r.activity for r in today_routines],
        "values": [float(r.duration) for r in today_routines],
    }

    # --- Calculate streak ---
    all_dates = list(Routine.objects.filter(user=user).values_list("date", flat=True).distinct())
    streak = 0
    for i in range(7):
        if today - timedelta(days=i) in all_dates:
            streak += 1
        else:
            break

    return render(request, "routine.html", {
        "routines": routines,
        "routine_summary": json.dumps(routine_summary),
        "streak": streak,
    })

def get_routine(request, id):
    routine = get_object_or_404(Routine, id=id, user=request.user)
    data = {
        'id': routine.id,
        'activity': routine.activity,
        'start_time': routine.start_time,
        'end_time': routine.end_time,
        'notes': routine.notes,
        'date': routine.date.strftime('%Y-%m-%d'),
    }
    return JsonResponse(data)


def delete_routine(request, id):
    routine = get_object_or_404(Routine, id=id, user=request.user)
    ActivityLog.objects.create(
        user=request.user,
        action="Deleted routine",
        details=f"Routine ID: {id}, Activity: {routine.activity}"
    )
    routine.delete()
    messages.success(request, 'Routine entry deleted successfully!')
    return redirect('routine')


# -----------------------------------
# 🔮 FUTURE PLANS
# -----------------------------------

def send_future_plan_reminder(plan):
    subject = f"Reminder for Future Plan: {plan.title}"
    message = (
        f"Dear {plan.user.username},\n\n"
        f"This is a reminder for your future plan: {plan.title}\n"
        f"Description: {plan.description}\nTarget Date: {plan.target_date}\n"
        f"Priority: {plan.priority}\nStatus: {plan.status}\n\nPlease make sure to update your progress!"
    )
    send_mail(subject, message, settings.EMAIL_HOST_USER, [plan.user.email])


def future_plans(request):
    if request.method == 'POST':
        title = request.POST['title']
        description = request.POST['description']
        target_date = request.POST['target_date']
        priority = request.POST['priority']
        status = request.POST['status']
        email_reminder = request.POST.get('email_reminder') == 'on'

        plan = FuturePlan.objects.create(
            user=request.user,
            title=title,
            description=description,
            target_date=target_date,
            priority=priority,
            status=status,
            email_reminder=email_reminder
        )
        ActivityLog.objects.create(
            user=request.user,
            action="Added future plan",
            details=f"Title: {title}, Target: {target_date}"
        )
        if email_reminder:
            target_date_aware = timezone.make_aware(timezone.datetime.strptime(target_date, '%Y-%m-%d'))
            reminder_date = target_date_aware - timedelta(days=1)
            if reminder_date > timezone.now():
                send_future_plan_reminder(plan)

        messages.success(request, 'Future plan added successfully!')
        return redirect('future_plans')

    plans = FuturePlan.objects.filter(user=request.user)
    return render(request, 'future_plan.html', {'plans': plans})


def get_future_plan(request, id):
    plan = get_object_or_404(FuturePlan, id=id, user=request.user)
    data = {
        'id': plan.id,
        'title': plan.title,
        'description': plan.description,
        'target_date': plan.target_date,
        'priority': plan.priority,
        'status': plan.status,
        'email_reminder': plan.email_reminder,
    }
    return JsonResponse(data)


def update_future_plan(request):
    if request.method == 'POST':
        plan_id = request.POST['id']
        plan = get_object_or_404(FuturePlan, id=plan_id, user=request.user)
        plan.title = request.POST['title']
        plan.description = request.POST['description']
        plan.target_date = request.POST['target_date']
        plan.priority = request.POST['priority']
        plan.status = request.POST['status']
        plan.email_reminder = 'email_reminder' in request.POST
        plan.save()
        ActivityLog.objects.create(
            user=request.user,
            action="Updated future plan",
            details=f"Plan ID: {plan_id}, Title: {plan.title}"
        )
        return JsonResponse({'success': True})
    return JsonResponse({'success': False})


def delete_future_plan(request, id):
    plan = get_object_or_404(FuturePlan, id=id, user=request.user)
    ActivityLog.objects.create(
        user=request.user,
        action="Deleted future plan",
        details=f"Plan ID: {id}, Title: {plan.title}"
    )
    plan.delete()
    messages.success(request, 'Future plan deleted successfully!')
    return redirect('future_plans')


# -----------------------------------
# 📈 ANALYTICS & LOGGING
# -----------------------------------
import json

def analytics(request):
    expenses = Expense.objects.filter(user=request.user).order_by('date')

    # Time-based expenses
    expense_labels = [exp.date.strftime("%d %b") for exp in expenses]
    expense_values = [float(exp.amount) for exp in expenses]

    # Category-wise breakdown
    category_summary = (
        Expense.objects.filter(user=request.user)
        .values('description')
        .annotate(total=Sum('amount'))
        .order_by('-total')[:6]
    )

    category_labels = [item['description'] for item in category_summary]
    category_values = [float(item['total']) for item in category_summary]

    context = {
        "expense_labels": json.dumps(expense_labels),
        "expense_values": json.dumps(expense_values),
        "category_labels": json.dumps(category_labels),
        "category_values": json.dumps(category_values),
    }
    return render(request, "analytics.html", context)


def analyze_user_data(request):
    ActivityLog.objects.create(
        user=request.user,
        action="AI analysis executed",
        details="User data analyzed successfully"
    )
    return JsonResponse({"message": "Done"})

# for net worth traking 
# --- JSON helpers for AJAX add salary/expense ---

from django.views.decorators.http import require_POST
from django.db.models import Sum
from django.utils import timezone
from django.http import JsonResponse
from django.contrib.auth.decorators import login_required
from .models import Expense, Salary


def _compute_net_worth(user):
    """Net worth = current-month salary - total expenses (all time or change to month if you prefer)."""
    total_expenses = Expense.objects.filter(user=user).aggregate(Sum('amount'))['amount__sum'] or 0
    now = timezone.now()
    current_month_salary = Salary.objects.filter(
        user=user, date__year=now.year, date__month=now.month
    ).aggregate(Sum('amount'))['amount__sum'] or 0
    return current_month_salary - total_expenses

@require_POST
@login_required
def add_salary_ajax(request):
    """
    POST fields: amount, date (YYYY-MM-DD)
    Returns: {success, net_worth}
    """
    try:
        amount = request.POST.get('amount')
        date = request.POST.get('date')
        if not amount or not date:
            return JsonResponse({'success': False, 'error': 'Missing fields'}, status=400)

        Salary.objects.create(user=request.user, amount=amount, date=date)
        net_worth = _compute_net_worth(request.user)
        return JsonResponse({'success': True, 'net_worth': net_worth})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=500)

@require_POST
@login_required
def add_expense_ajax(request):
    """
    POST fields: amount, description, payment_method, date, borrowed (optional on)
    Returns: {success, net_worth}
    """
    try:
        amount = request.POST.get('amount')
        description = request.POST.get('description')
        payment_method = request.POST.get('payment_method')
        date = request.POST.get('date')
        borrowed = request.POST.get('borrowed') == 'on'

        if not all([amount, description, payment_method, date]):
            return JsonResponse({'success': False, 'error': 'Missing fields'}, status=400)

        Expense.objects.create(
            user=request.user,
            amount=amount,
            description=description,
            payment_method=payment_method,
            date=date,
            borrowed=borrowed
        )
        net_worth = _compute_net_worth(request.user)
        return JsonResponse({'success': True, 'net_worth': net_worth})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=500)
