"""
URL configuration for config project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/6.1/topics/http/urls/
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
from django.urls import include, path
from django.views.generic import RedirectView
from rest_framework.authtoken.views import obtain_auth_token
from rest_framework.routers import DefaultRouter
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

from config.admin_site import transconnect_admin_site
from EntreprisesApp.api_view import EntreprisesViewSet
from EntreprisesApp.views import InscriptionView
from ExpeditionsApp.api_view import ExpeditionsViewSet
from OffresApp.api_view import OffresViewSet
from VehiculesApp.api_view import VehiculesViewSet

router = DefaultRouter()
router.register('expeditions', ExpeditionsViewSet, basename='expeditions')
router.register('vehicules', VehiculesViewSet, basename='vehicules')
router.register('offres', OffresViewSet, basename='offres')
router.register('entreprises', EntreprisesViewSet, basename='entreprises')

urlpatterns = [
    path('', RedirectView.as_view(pattern_name='expeditions:liste', permanent=False), name='home'),
    path('admin/', transconnect_admin_site.urls),
    path('comptes/', include('django.contrib.auth.urls')),
    path('comptes/inscription/', InscriptionView.as_view(), name='inscription'),
    path('expeditions/', include('ExpeditionsApp.urls')),
    path('vehicules/', include('VehiculesApp.urls')),
    path('offres/', include('OffresApp.urls')),
    path('api-auth/', include('rest_framework.urls')),
    path('api/auth/token/', obtain_auth_token, name='api-token'),
    path('api/auth/jwt/', TokenObtainPairView.as_view(), name='api-jwt'),
    path('api/auth/jwt/refresh/', TokenRefreshView.as_view(), name='api-jwt-refresh'),
    path('api/', include(router.urls)),
    path('entreprises/', include('EntreprisesApp.urls')),
]
