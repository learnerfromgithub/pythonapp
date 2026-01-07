# D:\quizapp\backend\authentication\models.py

from django.db import models
from django.contrib.auth.models import AbstractUser

# --- 1. Role Definitions ---
class Role(models.TextChoices):
    """Defines the possible roles for users in the system."""
    ADMIN = 'ADMIN', 'Admin'
    CONTENT_CREATOR = 'CONTENT_CREATOR', 'Content Creator'
    USER = 'USER', 'User'

# Default role for new users who sign up normally
DEFAULT_USER_ROLE = Role.USER

# --- 2. Custom User Model ---
class CustomUser(AbstractUser):
    """
    Custom user model extending Django's AbstractUser to add
    role-based access control, status tracking, and guest expiration.
    """
    
    # User Role Field
    role = models.CharField(
        max_length=50,
        choices=Role.choices,
        default=DEFAULT_USER_ROLE,
        verbose_name="User Role"
    )
    
    # Status fields for the Approval Workflow
    STATUS_CHOICES = [
        ('PENDING', 'Pending Approval'),
        ('APPROVED', 'Approved (Active)'),
        ('DENIED', 'Denied'),
        ('GUEST_ACTIVE', 'Guest (Active)'),
        ('GUEST_EXPIRED', 'Guest (Expired)'),
    ]
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default='PENDING',
        verbose_name="Account Status"
    )
    
    # Guest User Timer Field
    guest_expiry_time = models.DateTimeField(
        null=True, 
        blank=True, 
        verbose_name="Guest Access Expiry"
    )
    
    def __str__(self):
        """Returns the username and the display name of their role."""
        return f"{self.username} ({self.get_role_display()})"
    


class Category(models.Model):
    name = models.CharField(max_length=100, unique=True)

    class Meta:
        verbose_name = "Category"
        verbose_name_plural = "Categories"

    def __str__(self):
        return self.name
    
class Difficulty(models.Model):
    level = models.CharField(max_length=50, unique=True)

    def __str__(self):
        return self.level
