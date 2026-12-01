from config.api import ModelValidatedSerializer

from .models import Expedition


class ExpeditionsSerializer(ModelValidatedSerializer):
    class Meta:
        model = Expedition
        fields = (
            "id", "reference", "ville_depart", "ville_arrivee", "poids_kg",
            "date_souhaitee", "description", "statut", "entreprise", "created_at", "updated_at",
        )
        read_only_fields = ("id", "reference", "statut", "entreprise", "created_at", "updated_at")
