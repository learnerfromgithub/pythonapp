

from django.shortcuts import render, redirect
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.hashers import make_password
from django.contrib import messages
from django.utils import timezone
from datetime import timedelta
from .models import CustomUser, Role ,Category,Difficulty
from django.utils.crypto import get_random_string  # <-- ADD THIS
from .decorators import role_required
from quizapp.models import Achievement, UserAchievement
from django.contrib.auth.decorators import login_required

# Default Redirect URL for Approved Users (Matches quiz/urls.py)
DEFAULT_APPROVED_REDIRECT = 'home_dashboard'





# --- 1. Your Existing Auth Views (Simplified for brevity) ---
def register_view(request):
    """
    Handles user registration, setting role and default status (PENDING).
    """
    if request.method == "POST":
        username = request.POST.get("username")
        email = request.POST.get("email")
        password = request.POST.get("password")
        
        # New users signing up normally get the default 'USER' role
        user_role = Role.USER 
        
        # --- Validation Checks ---
        if CustomUser.objects.filter(username__iexact=username).exists():
            messages.error(request, "Username already exists.")
            return redirect("register")

        if CustomUser.objects.filter(email__iexact=email).exists():
            messages.error(request, "Email already registered.")
            return redirect("register")

        try:
            # Create user with default role (USER) and status (PENDING)
            CustomUser.objects.create(
                username=username,
                email=email,
                password=make_password(password), # Password ko hash karna
                role=user_role,
                status='PENDING', # New users are PENDING by default
                is_active=True # is_active ko True rakhte hain, status se control hoga
            )

            messages.success(request, "Account created successfully. Your account is PENDING approval.")
            return redirect("login")

        except Exception as e:
            # Handle potential database or other errors
            messages.error(request, f"An error occurred during registration: {e}")
            return redirect("register")

    # Pass the role choices to the template (though only Role.USER is allowed for normal signup)
    context = {'roles': Role.choices} 
    return render(request, "register.html", context)




def guest_signup_view(request):
    if request.method == "POST":
        temp_username = f"guest_{timezone.now().timestamp()}".replace('.', '')
        guest_expiry = timezone.now() + timedelta(hours=24)
        temp_password = get_random_string(12)

        # Create a dummy email instead of None
        temp_email = f"{temp_username}@guest.local"

        guest_user = CustomUser.objects.create(
            username=temp_username,
            email=temp_email,
            password=make_password(temp_password),
            role=Role.USER,
            status='GUEST_ACTIVE',
            guest_expiry_time=guest_expiry,
            is_active=True
        )

        guest_user.backend = 'django.contrib.auth.backends.ModelBackend'
        login(request, guest_user)
        return redirect('home_dashboard') # Redirect to user dashboard
    return render(request, "guest_signup_prompt.html")


# --- 3. Login View with Status and Expiry Check ---
# --- 3. Login View with Status and Expiry Check (FIXED) ---
def login_view(request):
    """
    Handles user login, checking account status and guest expiry.
    """
    if request.method == "POST":
        username = request.POST.get("username")
        password = request.POST.get("password")

        user = authenticate(request, username=username, password=password)

        if user is not None:
            
            # --- FIX: Superuser Bypass ---
            # If the user is a Superuser, they are implicitly trusted and APPROVED, 
            # regardless of what the custom 'status' field says (which defaults to PENDING).
            if user.is_superuser:
                login(request, user)
                messages.success(request, "Welcome back, Super Admin!")
                # Superusers should always be redirected to the admin dashboard
                return redirect("admin_dashboard")
            # --- End FIX ---
            
            # --- Status and Expiry Check for Non-Superusers ---
            if user.status == 'PENDING':
                messages.warning(request, "Your account is currently PENDING approval. Please wait for an Admin.")
                return redirect("login")
            
            elif user.status == 'DENIED':
                messages.error(request, "Your account approval has been DENIED. Contact support.")
                return redirect("login")
                
            elif user.status == 'GUEST_ACTIVE':
                # Check for Guest Expiration (Logic remains the same)
                if user.guest_expiry_time and user.guest_expiry_time < timezone.now():
                    user.status = 'GUEST_EXPIRED'
                    user.save()
                    messages.error(request, "Your Guest account has EXPIRED. Please register for full access.")
                    return redirect("login")
                
                # If GUEST_ACTIVE and not expired, proceed to login
                login(request, user)
                messages.success(request, f"Welcome back, Guest! Time remaining: {(user.guest_expiry_time - timezone.now()).total_seconds()//3600} hours.")
                return redirect(DEFAULT_APPROVED_REDIRECT)

            elif user.status == 'APPROVED':
                # Fully Approved User (Non-Superuser)
                login(request, user)
                messages.success(request, f"Welcome back, {user.get_role_display()}!")
                
                # --- Role-based redirect ---
                if user.role == Role.ADMIN: # This is for Admins NOT created via createsuperuser
                    return redirect("admin_dashboard")
                elif user.role == Role.CONTENT_CREATOR:
                    return redirect("content_creator_dashboard")
                else: # Default for Role.USER
                    return redirect(DEFAULT_APPROVED_REDIRECT)
            
            else:
                messages.error(request, "Your account status is inactive or expired. Please contact support.")
                return redirect("login")
            
        else:
            messages.error(request, "Invalid username or password.")
            return redirect("login")

    return render(request, "login.html")


# --- 4. Logout View ---
def logout_view(request):
    """
    Handles user logout.
    """
    logout(request)
    messages.info(request, "You have been logged out.")
    return redirect("login")

# --- 2. Dashboard Views ---


@login_required(login_url='login')



@login_required
@role_required(['ADMIN'])
def admin_dashboard(request):
    return render(request, "admin_dashboard.html")




@login_required
def approve_users(request):
    pending_users = CustomUser.objects.filter(status='PENDING')
    return render(request, "approve_users.html", {"pending_users": pending_users})

@login_required(login_url='login')
def approve_user(request, user_id):
    """Approve a user account."""
    user = CustomUser.objects.get(id=user_id)
    user.status = 'APPROVED'
    user.save()
    messages.success(request, "User Approved!")
    return redirect("approve_users")


@login_required(login_url='login')
def deny_user(request, user_id):
    """Deny a user account."""
    user = CustomUser.objects.get(id=user_id)
    user.status = 'DENIED'
    user.save()
    messages.error(request, "User Denied!")
    return redirect("approve_users")



@login_required
def user_dashboard(request):
    if request.user.status == 'GUEST_EXPIRED':
        return redirect('guest_expired_page')
    return render(request, "home_dashboard.html")


@login_required(login_url='login')
def create_creator_view(request):
    if not request.user.role == Role.ADMIN and not request.user.is_superuser:
        messages.error(request, "Only Admin can create creators!")
        return redirect("admin_dashboard")

    if request.method == "POST":
        username = request.POST.get("username")
        email = request.POST.get("email")
        password = request.POST.get("password")

        # Check duplicates
        if CustomUser.objects.filter(username=username).exists():
            messages.error(request, "Username already exists.")
            return redirect("create_creator")

        if CustomUser.objects.filter(email=email).exists():
            messages.error(request, "Email already exists.")
            return redirect("create_creator")

        # Create Creator directly APPROVED
        CustomUser.objects.create(
            username=username,
            email=email,
            password=make_password(password),
            role=Role.CONTENT_CREATOR,
            status='APPROVED',   # CREATOR DOES NOT NEED APPROVAL
            is_active=True
        )

        messages.success(request, "Content Creator Created Successfully!")
        return redirect("admin_dashboard")

    return render(request, "create_creator.html")

@login_required
def category_list(request):
    categories = Category.objects.all()
    return render(request, 'category_list.html', {'categories': categories})

@login_required
def category_create(request):
    if request.method == "POST":
        name = request.POST.get("name")
        
        # Avoid duplicates
        if Category.objects.filter(name__iexact=name).exists():
            return render(request, 'category_create.html', {
                'error': "Category already exists!"
            })
        
        Category.objects.create(name=name)
        return redirect('category_list')

    return render(request, 'category_create.html')
@login_required
def difficulty_list(request):
    difficulties = Difficulty.objects.all()
    return render(request, 'difficulty_list.html', {'difficulties': difficulties})

@login_required
def difficulty_create(request):
    if request.method == "POST":
        level = request.POST.get("level")
        
        # Duplicate check (e.g., Easy vs easy)
        if Difficulty.objects.filter(level__iexact=level).exists():
            return render(request, 'difficulty_create.html', {
                'error': "This difficulty level already exists!"
            })
        
        Difficulty.objects.create(level=level)
        return redirect('difficulty_list')

    return render(request, 'difficulty_create.html')



# 1. Saari achievements dekhne ke liye
def achievement_list(request):
    achievements = Achievement.objects.all()
    return render(request, 'achievement_list.html', {'achievements': achievements})

# 2. Nayi achievement add karne ke liye
def achievement_create(request):
    if request.method == "POST":
        title = request.POST.get('title', '')
        description = request.POST.get('description', '')
        category = request.POST.get('category', 'streaks')
        rarity = request.POST.get('rarity', 'common')
        
        # FIX: Form se aane wala data text hota hai, isay number (int) banana zaroori hai
        try:
            points = int(request.POST.get('points', 0))
            target_value = int(request.POST.get('target_value', 0))
        except ValueError:
            points = 0
            target_value = 0

        image = request.FILES.get('image')

        if not description:
            return render(request, 'achievement_form.html', {'error': 'Description is required!'})

        # Model creation
        Achievement.objects.create(
            title=title,
            description=description,
            category=category,
            rarity=rarity,
            points=points,
            target_value=target_value,
            image=image
        )
        return redirect('achievement_list')

    return render(request, 'achievement_form.html')

def user_achievement_list(request):
    # Base Query
    user_progress = UserAchievement.objects.all().select_related('user', 'achievement')

    # 1. Search by Username
    search_query = request.GET.get('search', '')
    if search_query:
        user_progress = user_progress.filter(user__username__icontains=search_query)

    # 2. Filter by Category
    category_filter = request.GET.get('category', '')
    if category_filter and category_filter != 'all':
        user_progress = user_progress.filter(achievement__category=category_filter)

    # 3. Filter by Rarity
    rarity_filter = request.GET.get('rarity', '')
    if rarity_filter and rarity_filter != 'all':
        user_progress = user_progress.filter(achievement__rarity=rarity_filter)

    # Sorting
    user_progress = user_progress.order_by('-unlocked_at')

    context = {
        'user_progress': user_progress,
        'search_query': search_query,
        'category_filter': category_filter,
        'rarity_filter': rarity_filter,
    }
    return render(request, 'user_progress_list.html', context)