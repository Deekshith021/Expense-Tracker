from django.urls import path, include
from django.contrib.auth.decorators import login_required
from .views import (
    signup,
    user_login,
    user_logout,
    home,                     # ✅ Home view
    expense,
    edit_expense,
    delete_expense,
    routine,
    future_plans,
    get_expense_data,
    update_expense_ajax,
    get_routine,              # ✅ For editing routine
    delete_routine,           # ✅ For deleting routine entry
    get_future_plan, 
    update_future_plan,       # ✅ For editing future plan
    delete_future_plan,       # ✅ For deleting future plan
    analytics,                # ✅ Analytics page
    add_salary, 
    get_salary_data, 
    update_salary_ajax,
    delete_salary, 
    # New endpoints for dynamic net worth
    add_salary_ajax,
    add_expense_ajax,
)

urlpatterns = [
    # ---------------- User Authentication ----------------
    path('signup/', signup, name='signup'),
    path('login/', user_login, name='login'),
    path('logout/', user_logout, name='logout'),

    # ---------------- Home ----------------
    path('home/', login_required(home), name='home'),

    # ---------------- Expense Management ----------------
    path('expense/', login_required(expense), name='expense'),
    path('expense/edit/<int:id>/', login_required(edit_expense), name='edit_expense'),
    path('expense/delete/<int:id>/', login_required(delete_expense), name='delete_expense'),
    path('expense/get/<int:id>/', login_required(get_expense_data), name='get_expense_data'),
    path('expense/update/', login_required(update_expense_ajax), name='update_expense_ajax'),

    # ✅ AJAX endpoint to add expense and return updated net worth
    path('expense/add/', login_required(add_expense_ajax), name='add_expense_ajax'),

    # ---------------- Routine Management ----------------
    path('routine/', login_required(routine), name='routine'),
    path('routine/get/<int:id>/', login_required(get_routine), name='get_routine'),
    path('routine/delete/<int:id>/', login_required(delete_routine), name='delete_routine'),

    # ---------------- Future Plans ----------------
    path('future_plans/', login_required(future_plans), name='future_plans'),
    path('future_plans/get/<int:id>/', login_required(get_future_plan), name='get_future_plan'),
    path('future_plans/update/', login_required(update_future_plan), name='update_future_plan'),
    path('future_plans/delete/<int:id>/', login_required(delete_future_plan), name='delete_future_plan'),

    # ---------------- Analytics ----------------
    path('analytics/', login_required(analytics), name='analytics'),

    # ---------------- Salary Management ----------------
    path('salary/add/', login_required(add_salary_ajax), name='add_salary_ajax'),  # ✅ updated
    path('salary/get/<int:id>/', login_required(get_salary_data), name='get_salary_data'),
    path('salary/update/', login_required(update_salary_ajax), name='update_salary_ajax'),
    path('delete_salary/<int:id>/', login_required(delete_salary), name='delete_salary'),

    # ---------------- AI Assistant (if needed) ----------------
    # path('ai/', include('ai_assistant.urls')),
    # ---- for rotines
    path("routine/", login_required(routine), name="routine"),
    path("routine/", routine, name="routine"),

]
