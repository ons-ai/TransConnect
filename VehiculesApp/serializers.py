from config.api import ModelValidatedSerializer

from .models import Vehicule


class VehiculesSerializer(ModelValidatedSerializer):
    class Meta:
        model = Vehicule
        fields = (
            "id",
            "immatriculation",
            "type_vehicule",
            "capacite_kg",
            "disponible",
            "entreprise",
            "created_at",
            "updated_at",
        )
        read_only_fields = ("id", "disponible", "entreprise", "created_at", "updated_at")
