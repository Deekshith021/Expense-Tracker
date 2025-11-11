from tracker_app.models import Expense, Salary, FuturePlan, Routine
from django.db.models import Sum

def get_user_financial_summary(user):
    """
    Returns a summarized text of the user's financial data
    (for AI assistant use).
    """
    expenses = Expense.objects.filter(user=user)
    total_expenses = expenses.aggregate(Sum("amount"))["amount__sum"] or 0

    total_salary = Salary.objects.filter(user=user).aggregate(Sum("amount"))["amount__sum"] or 0
    savings = total_salary - total_expenses

    plans = FuturePlan.objects.filter(user=user).count()
    routines = Routine.objects.filter(user=user).count()

    summary = (
        f"User: {user.username}\n"
        f"Total Salary: ₹{total_salary}\n"
        f"Total Expenses: ₹{total_expenses}\n"
        f"Net Savings: ₹{savings}\n"
        f"Future Plans: {plans}\n"
        f"Routines Logged: {routines}\n"
        "Give suggestions for financial improvement or saving tips."
    )
    return summary
