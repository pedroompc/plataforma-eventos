from django.urls import path

from . import views

app_name = "eventos"
urlpatterns = [
    path("", views.home, name="home"),
    path("eventos/", views.lista, name="lista"),
    path("eventos/<int:codigo>/", views.detalhe, name="detalhe"),
    path("eventos/<int:codigo>/comprar/", views.comprar, name="comprar"),
    path("pagamento/<str:cod_pg>/", views.pagamento, name="pagamento"),
    path("meus-ingressos/", views.meus_ingressos, name="meus_ingressos"),
]
