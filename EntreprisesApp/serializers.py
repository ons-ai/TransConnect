from rest_framework import serializers

from .models import Entreprise


class EntreprisesSerializer(serializers.ModelSerializer):
    class Meta:
        model = Entreprise
        fields = (
            "id", "raison_sociale", "matricule_fiscal", "type_entreprise",
            "adresse", "created_at", "updated_at",
        )
        read_only_fields = fields
