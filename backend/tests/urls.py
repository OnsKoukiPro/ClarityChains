from django.urls import include, path

urlpatterns = [path('api/procurement/', include('apps.procurement.urls'))]
