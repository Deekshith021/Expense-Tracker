from django.db import models
from django.contrib.auth.models import User
from django.utils import timezone

class Expense(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    amount = models.FloatField()
    description = models.TextField()
    payment_method = models.CharField(max_length=100)
    date = models.DateField()
    borrowed = models.BooleanField(default=False)

class Salary(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    amount = models.FloatField()
    date = models.DateTimeField(default=timezone.now)

class FixedExpense(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    amount = models.FloatField()
    description = models.TextField()
    due_date = models.DateField()

class Routine(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    activity = models.CharField(max_length=100)
    start_time = models.TimeField()
    end_time = models.TimeField()
    duration = models.FloatField(default=0.0)
    notes = models.TextField(blank=True, null=True)
    date = models.DateField()

    def __str__(self):
        return f"{self.activity} ({self.date})"

class FuturePlan(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    title = models.CharField(max_length=200)
    description = models.TextField()
    target_date = models.DateField()
    priority = models.CharField(max_length=50)
    status = models.CharField(max_length=50)
    email_reminder = models.BooleanField(default=False)
    
    def __str__(self):
        return self.title
    
    #for log user data (Deekshith)
    from django.db import models
from django.contrib.auth.models import User

class ActivityLog(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    action = models.CharField(max_length=200)
    timestamp = models.DateTimeField(auto_now_add=True)
    details = models.TextField(blank=True, null=True)

    def __str__(self):
        return f"{self.user.username} - {self.action} - {self.timestamp.strftime('%Y-%m-%d %H:%M')}"
