from rest_framework.viewsets import ReadOnlyModelViewSet

from .models import Entreprise
from .serializers import EntreprisesSerializer


class EntreprisesViewSet(ReadOnlyModelViewSet):
    serializer_class = EntreprisesSerializer
    queryset = Entreprise.objects.order_by("raison_sociale", "pk")
