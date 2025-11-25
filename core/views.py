from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import login, authenticate, logout
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db.models import Q
from .models import *
from .forms import *

def home(request):
    categories = Category.objects.all()[:8]
    featured_jobs = Job.objects.filter(is_active=True).order_by('-created_at')[:6]
    featured_freelancers = FreelancerProfile.objects.all().order_by('-rating')[:4]
    
    context = {
        'categories': categories,
        'featured_jobs': featured_jobs,
        'featured_freelancers': featured_freelancers,
    }
    return render(request, 'home.html', context)

def signup_view(request):
    if request.method == 'POST':
        form = CustomUserCreationForm(request.POST)
        if form.is_valid():
            user = form.save()
            
            # Create profile based on user type
            if user.user_type == 'freelancer':
                FreelancerProfile.objects.create(user=user)
            else:
                EmployerProfile.objects.create(user=user)
                
            login(request, user)
            messages.success(request, 'Account created successfully! Please complete your profile.')
            return redirect('profile_edit')
    else:
        form = CustomUserCreationForm()
    
    return render(request, 'auth/signup.html', {'form': form})

def login_view(request):
    if request.method == 'POST':
        form = LoginForm(request.POST)
        if form.is_valid():
            username = form.cleaned_data['username']
            password = form.cleaned_data['password']
            user = authenticate(request, username=username, password=password)
            
            if user is not None:
                login(request, user)
                messages.success(request, f'Welcome back, {username}!')
                return redirect('home')
            else:
                messages.error(request, 'Invalid username or password')
    else:
        form = LoginForm()
    
    return render(request, 'auth/login.html', {'form': form})

@login_required
def logout_view(request):
    logout(request)
    messages.success(request, 'You have been logged out successfully!')
    return redirect('home')

@login_required
def profile_view(request, username=None):
    if username:
        user = get_object_or_404(CustomUser, username=username)
    else:
        user = request.user
    
    context = {'profile_user': user}
    
    if user.user_type == 'freelancer':
        context['freelancer_profile'] = get_object_or_404(FreelancerProfile, user=user)
    else:
        context['employer_profile'] = get_object_or_404(EmployerProfile, user=user)
        context['posted_jobs'] = Job.objects.filter(employer=context['employer_profile'])
    
    return render(request, 'profiles/profile.html', context)

@login_required
def profile_edit(request):
    if request.user.user_type == 'freelancer':
        profile = get_object_or_404(FreelancerProfile, user=request.user)
        form_class = FreelancerProfileForm
    else:
        profile = get_object_or_404(EmployerProfile, user=request.user)
        form_class = EmployerProfileForm
    
    # ADD THIS: Create form for user profile (includes bio)
    user_form = UserProfileForm(request.POST or None, request.FILES or None, instance=request.user)
    
    if request.method == 'POST':
        form = form_class(request.POST, request.FILES, instance=profile)
        
        # Check both forms
        if form.is_valid() and user_form.is_valid():
            form.save()
            user_form.save()  # THIS SAVES THE BIO
            messages.success(request, 'Profile updated successfully!')
            return redirect('profile')
    else:
        form = form_class(instance=profile)
    
    skills = Skill.objects.all()
    categories = Category.objects.all()
    
    return render(request, 'profiles/profile_edit.html', {
        'form': form, 
        'user_form': user_form,  # ADD THIS
        'skills': skills,
        'categories': categories
    })
def job_list(request):
    jobs = Job.objects.filter(is_active=True).order_by('-created_at')
    categories = Category.objects.all()
    
    # Filtering
    category_id = request.GET.get('category')
    search_query = request.GET.get('search')
    
    if category_id:
        jobs = jobs.filter(category_id=category_id)
    
    if search_query:
        jobs = jobs.filter(
            Q(title__icontains=search_query) |
            Q(description__icontains=search_query) |
            Q(skills_required__name__icontains=search_query)
        ).distinct()
    
    context = {
        'jobs': jobs,
        'categories': categories,
    }
    return render(request, 'jobs/job_list.html', context)

def freelancer_list(request):
    freelancers = FreelancerProfile.objects.all().order_by('-rating')
    skills = Skill.objects.all()
    
    skill_filter = request.GET.get('skill')
    if skill_filter:
        freelancers = freelancers.filter(skills__id=skill_filter)
    
    context = {
        'freelancers': freelancers,
        'skills': skills,
    }
    return render(request, 'profiles/freelancer_list.html', context)

@login_required
def job_create(request):
    if request.user.user_type != 'employer':
        messages.error(request, 'Only employers can post jobs')
        return redirect('home')
    
    employer_profile = get_object_or_404(EmployerProfile, user=request.user)
    
    if request.method == 'POST':
        form = JobForm(request.POST)
        if form.is_valid():
            job = form.save(commit=False)
            job.employer = employer_profile
            job.save()
            form.save_m2m()  # Save many-to-many data
            messages.success(request, 'Job posted successfully!')
            return redirect('job_list')
    else:
        form = JobForm()
    
    return render(request, 'jobs/job_create.html', {'form': form})

# Add this function to your views.py
def job_detail(request, job_id):
    job = get_object_or_404(Job, id=job_id)
    similar_jobs = Job.objects.filter(
        category=job.category, 
        is_active=True
    ).exclude(id=job.id).order_by('-created_at')[:3]
    
    # Handle job applications
    if request.method == 'POST' and request.user.is_authenticated and request.user.user_type == 'freelancer':
        proposal = request.POST.get('proposal')
        bid_amount = request.POST.get('bid_amount')
        
        # Create job application
        freelancer_profile = FreelancerProfile.objects.get(user=request.user)
        application = JobApplication.objects.create(
            job=job,
            freelancer=freelancer_profile,
            proposal=proposal,
            bid_amount=bid_amount
        )
        messages.success(request, 'Your application has been submitted!')
        return redirect('job_detail', job_id=job.id)
    
    context = {
        'job': job,
        'similar_jobs': similar_jobs,
    }
    return render(request, 'jobs/job_detail.html', context)