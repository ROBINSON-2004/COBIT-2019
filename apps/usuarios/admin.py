from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import Usuario


@admin.register(Usuario)
class UsuarioAdmin(UserAdmin):
    list_display = ("username", "email", "first_name", "last_name", "is_active", "is_staff")
    readonly_fields = ("last_login", "date_joined", "actualizado_en")
    fieldsets = UserAdmin.fieldsets + (
        ("Trazabilidad", {"fields": ("actualizado_en",)}),
    )
