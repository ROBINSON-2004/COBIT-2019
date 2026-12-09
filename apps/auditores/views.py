"""Vistas del perfil del auditor."""

import mimetypes
import os

from django.contrib import messages
from django.http import FileResponse, Http404
from django.shortcuts import redirect, render

from apps.historial import services as historial

from .forms import PerfilAuditorForm
from .models import Auditor


def perfil(request):
    auditor = Auditor.objects.filter(usuario=request.user).first()
    creando = auditor is None
    if request.method == "POST":
        form = PerfilAuditorForm(
            request.POST, request.FILES, instance=auditor, usuario=request.user
        )
        if form.is_valid():
            guardado = form.save()
            historial.registrar_historial(
                request.user,
                historial.CREACION if creando else historial.EDICION,
                "Auditor",
                guardado.pk,
                {"campos": sorted(form.changed_data)},
            )
            messages.success(request, "Perfil guardado correctamente.")
            return redirect("auditores:perfil")
    else:
        form = PerfilAuditorForm(instance=auditor, usuario=request.user)
    return render(request, "auditores/perfil.html", {"form": form, "auditor": auditor})


def foto_perfil(request):
    auditor = Auditor.objects.filter(usuario=request.user).first()
    if auditor is None or not auditor.foto:
        raise Http404
    tipo = mimetypes.guess_type(os.path.basename(auditor.foto.name))[0] or "application/octet-stream"
    return FileResponse(auditor.foto.open("rb"), content_type=tipo)
