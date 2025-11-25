from django import forms
from django.contrib.auth.forms import UserCreationForm, AuthenticationForm
from .models import User

class CadastroForm(UserCreationForm):
    class Meta:
        model = User
        fields = ['username', 'curso', 'email', 'password1', 'password2', 'is_admin']

class LoginForm(AuthenticationForm):
    class Meta:
        model = User
        fields = ['username', 'password']
