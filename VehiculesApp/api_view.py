from config.api import EntrepriseOwnedViewSet
from config.permissions import IsTransporteur
from OffresApp.models import Offre

from .models import Vehicule
from .serializers import VehiculesSerializer


class VehiculesViewSet(EntrepriseOwnedViewSet):
    serializer_class = VehiculesSerializer
    creation_permission = IsTransporteur
    queryset = Vehicule.objects.order_by("immatriculation")

    def get_queryset(self):
        queryset = super().get_queryset()
        if self.action == "destroy":
            return queryset.exclude(offres__statut=Offre.Statut.ACCEPTEE)
        return queryset
