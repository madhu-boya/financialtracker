import logging
import os
from django.conf import settings
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from .forms import UserRegisterForm, TransactionForm, BudgetForm
from .models import Transaction, Budget
from django.db.models import Sum
from django.contrib import messages
from datetime import datetime
from calendar import month_name
from django.contrib.auth.forms import AuthenticationForm

from django.core.mail import send_mail

logger = logging.getLogger(__name__)

def home_view(request):
    return render(request, 'home.html')

def signup_view(request):
    if request.method == 'POST':
        form = UserRegisterForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, 'Account created successfully! You can now log in.')
            return redirect('login')
    else:
        form = UserRegisterForm()
    return render(request, 'register.html', {'form': form})



def login_view(request):
    form = AuthenticationForm()
    if request.method == 'POST':
        form = AuthenticationForm(request, data=request.POST)
        if form.is_valid():
            username = form.cleaned_data.get('username')
            password = form.cleaned_data.get('password')
            user = authenticate(request, username=username, password=password)
            if user is not None:
                login(request, user)
                return redirect('dashboard')
            else:
                messages.error(request, 'Invalid username or password.')
        else:
            messages.error(request, 'Please correct the error below.')
    return render(request, 'login.html', {'form': form})


def logout_view(request):
    logout(request)
    return redirect('home')

@login_required
def delete_transaction_view(request, pk):
    transaction = get_object_or_404(Transaction, pk=pk, user=request.user)
    if request.method == 'POST':
        transaction.delete()
        return redirect('dashboard')
    return redirect('dashboard')
@login_required
def dashboard_view(request):
    transactions = Transaction.objects.filter(user=request.user)
    income_total = transactions.filter(type='income').aggregate(total=Sum('amount'))['total'] or 0
    expense_total = transactions.filter(type='expense').aggregate(total=Sum('amount'))['total'] or 0
    savings = income_total - expense_total

    # For Chart.js (optional for category charts later)
    income_categories = transactions.filter(type='income').values('category').annotate(total=Sum('amount'))
    expense_categories = transactions.filter(type='expense').values('category').annotate(total=Sum('amount'))

    context = {
        'income_total': income_total,
        'expense_total': expense_total,
        'savings': savings,
        'transactions': transactions,
        'income_categories': income_categories,
        'expense_categories': expense_categories,
    }
    return render(request, 'dashboard.html', context)

@login_required

def add_transaction_view(request):
    if request.method == 'POST':
        form = TransactionForm(request.POST)
        if form.is_valid():
            transaction = form.save(commit=False)
            transaction.user = request.user
            transaction.save()

            # Check if expense exceeds budget
            if transaction.type == 'expense':
                budget = Budget.objects.filter(user=request.user, category=transaction.category).first()
                if budget:
                    expenses = Transaction.objects.filter(
                        user=request.user,
                        type='expense',
                        category=transaction.category
                    ).aggregate(total=Sum('amount'))['total'] or 0

                    if expenses > budget.amount:
                        subject = 'Budget Exceeded Alert!'
                        message = (
                            f'Hi {request.user.username},\n\n'
                            f'You have exceeded your budget for {transaction.category}.\n\n'
                            f'Budget: {budget.amount}\n'
                            f'Current Spending: {expenses}'
                        )
                        from_email = settings.DEFAULT_FROM_EMAIL
                        recipient_list = [request.user.email]
                        try:
                            send_mail(subject, message, from_email, recipient_list, fail_silently=False)
                            messages.warning(request, f'Budget exceeded for {transaction.category}. Email notification sent!')
                        except Exception as email_error:
                            messages.warning(request, f'Budget exceeded for {transaction.category}, but email could not be sent. Check SMTP settings or SendGrid account credits.')
                            logger.exception('Budget alert email failed')

            return redirect('dashboard')
    else:
        form = TransactionForm()

    return render(request, 'add_transaction.html', {'form': form})



@login_required
def edit_transaction_view(request, pk):
    transaction = get_object_or_404(Transaction, pk=pk, user=request.user)
    if request.method == 'POST':
        form = TransactionForm(request.POST, instance=transaction)
        if form.is_valid():
            form.save()
            return redirect('dashboard')
    else:
        form = TransactionForm(instance=transaction)
    return render(request, 'edit_transaction.html', {'form': form})



@login_required
def report_view(request):
    transactions = Transaction.objects.filter(user=request.user)
    month_param = request.GET.get('month')
    year_param = request.GET.get('year')
    now = datetime.now()

    try:
        selected_month = int(month_param) if month_param else now.month
    except (TypeError, ValueError):
        selected_month = now.month

    try:
        selected_year = int(year_param) if year_param else now.year
    except (TypeError, ValueError):
        selected_year = now.year

    monthly_transactions = transactions.filter(date__month=selected_month, date__year=selected_year)
    if monthly_transactions.exists():
        report_title = f"Report for {month_name[selected_month]} {selected_year}"
        report_transactions = monthly_transactions.order_by('-date')
        income = monthly_transactions.filter(type='income').aggregate(total=Sum('amount'))['total'] or 0
        expenses = monthly_transactions.filter(type='expense').aggregate(total=Sum('amount'))['total'] or 0
        monthly_transactions_exist = True
    else:
        report_title = 'All-time Report'
        report_transactions = transactions.order_by('-date')
        income = transactions.filter(type='income').aggregate(total=Sum('amount'))['total'] or 0
        expenses = transactions.filter(type='expense').aggregate(total=Sum('amount'))['total'] or 0
        monthly_transactions_exist = False

    months = [(i, month_name[i]) for i in range(1, 13)]
    transaction_years = sorted({transaction.date.year for transaction in transactions}, reverse=True)
    if now.year not in transaction_years:
        transaction_years.insert(0, now.year)
    years = transaction_years or [now.year]

    context = {
        'income': income,
        'expenses': expenses,
        'transactions': report_transactions,
        'selected_month': selected_month,
        'selected_year': selected_year,
        'months': months,
        'years': years,
        'report_title': report_title,
        'monthly_transactions_exist': monthly_transactions_exist,
    }
    return render(request, 'report.html', context)

@login_required
def budget_view(request):
    budgets = Budget.objects.filter(user=request.user)
    if request.method == 'POST':
        form = BudgetForm(request.POST)
        if form.is_valid():
            budget = form.save(commit=False)
            budget.user = request.user
            budget.save()
            return redirect('budget')
    else:
        form = BudgetForm()

    return render(request, 'budget.html', {'budgets': budgets, 'form': form})
