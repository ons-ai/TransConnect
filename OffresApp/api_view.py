from config.api import EntrepriseOwnedViewSet
from config.permissions import IsTransporteur
from EntreprisesApp.models import Utilisateur

from .models import Offre
from .serializers import OffresSerializer


class OffresViewSet(EntrepriseOwnedViewSet):
    serializer_class = OffresSerializer
    creation_permission = IsTransporteur
    owner_field = "transporteur"
    queryset = Offre.objects.order_by("-created_at", "-pk")

    def get_queryset(self):
        queryset = super().get_queryset()
        user = self.request.user
        if not user.is_authenticated:
            return queryset.none()
        if user.role == Utilisateur.Role.ADMIN:
            return queryset

        entreprise = getattr(user, "entreprise", None)
        if entreprise is not None:
            if user.role == Utilisateur.Role.TRANSPORTEUR:
                return queryset.filter(transporteur=entreprise)
            if user.role == Utilisateur.Role.CHARGEUR:
                return queryset.filter(expedition__entreprise=entreprise)
        return queryset.none()
