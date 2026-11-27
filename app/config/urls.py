from django.contrib import admin
from django.urls import include, path

from eventos.relatorios import relatorios

urlpatterns = [
    path("admin/relatorios/", relatorios, name="admin_relatorios"),
    path("admin/", admin.site.urls),
    path("", include("eventos.urls")),
]
