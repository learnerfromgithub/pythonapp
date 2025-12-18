# D:\quizapp\backend\authentication\serializers.py

from rest_framework import serializers
from .models import CustomUser
from django.contrib.auth.hashers import make_password
class CustomUserSerializer(serializers.ModelSerializer):
    class Meta:
        model = CustomUser
        # Fields you want to expose via API
        fields = [
            'id',
            'username',
            'email',
            'role',
            'status',
            'guest_expiry_time',
        ]
        read_only_fields = ['id', 'status', 'guest_expiry_time']  # Optional





class CustomUserSerializer(serializers.ModelSerializer):

    password = serializers.CharField(write_only=True, required=False)

    class Meta:
        model = CustomUser
        fields = [
            'id',
            'username',
            'email',
            'password',
            'role',
            'status',
            'guest_expiry_time',
        ]
        read_only_fields = ['id', 'status', 'guest_expiry_time']

    # Create user (POST)
    def create(self, validated_data):
        if "password" in validated_data:
            validated_data["password"] = make_password(validated_data["password"])
        return super().create(validated_data)

    # Update user (PUT/PATCH)
    def update(self, instance, validated_data):
        if "password" in validated_data:
            validated_data["password"] = make_password(validated_data["password"])
        return super().update(instance, validated_data)