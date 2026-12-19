"""
URL configuration for cadeia_dominial project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/5.2/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.contrib import admin
from django.urls import path, include
from django.views.generic import RedirectView
from django.contrib.auth import views as auth_views
from dominial.views.ajuda_views import ajuda

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', RedirectView.as_view(url='/dominial/', permanent=True)),  # Redirecionar raiz para /dominial/
    path('dominial/', include('dominial.urls')),  # Incluir todas as URLs de dominial com o prefixo dominial/
    path('dominial/', include('ia_ocr.urls')),  # Telas de IA/OCR no mesmo prefixo (hierarquia TI→Imóvel→Documento)
    path('ajuda/', ajuda, name='ajuda'),
    
    # URLs de autenticação
    path('accounts/login/', auth_views.LoginView.as_view(template_name='registration/login.html'), name='login'),
    path('accounts/logout/', auth_views.LogoutView.as_view(), name='logout'),
]
