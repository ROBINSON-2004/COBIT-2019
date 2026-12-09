from django.contrib import admin

from .models import Auditor


@admin.register(Auditor)
class AuditorAdmin(admin.ModelAdmin):
    list_display = ("nombres", "apellidos", "identificacion", "profesion")
    exclude = ("foto", "firma_dibujada")
