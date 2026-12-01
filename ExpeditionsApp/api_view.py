from rest_framework.decorators import action
from rest_framework.response import Response

from config.api import EntrepriseOwnedViewSet
from config.permissions import IsChargeur
from OffresApp.serializers import OffresSerializer

from .models import Expedition
from .serializers import ExpeditionsSerializer


class ExpeditionsViewSet(EntrepriseOwnedViewSet):
    serializer_class = ExpeditionsSerializer
    creation_permission = IsChargeur
    owner_actions = EntrepriseOwnedViewSet.owner_actions | {"offres"}
    queryset = Expedition.objects.order_by("-created_at", "-pk")

    def get_queryset(self):
        queryset = super().get_queryset()
        if self.action == "list":
            queryset = queryset.filter(statut=Expedition.Statut.PUBLIEE)
        return queryset

    @action(detail=True, methods=["get"], serializer_class=OffresSerializer)
    def offres(self, request, pk=None):
        offres = self.get_object().offres.order_by("-created_at", "-pk")
        return Response(self.get_serializer(offres, many=True).data)
