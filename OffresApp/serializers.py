from rest_framework import serializers

from config.api import ModelValidatedSerializer

from .models import Offre


class OffresSerializer(ModelValidatedSerializer):
    class Meta:
        model = Offre
        fields = (
            "id", "prix", "delai_jours", "statut", "date_proposition",
            "expedition", "transporteur", "vehicule", "created_at", "updated_at",
        )
        read_only_fields = ("id", "statut", "date_proposition", "transporteur", "created_at", "updated_at")

    def get_fields(self):
        fields = super().get_fields()
        if self.instance is not None:
            fields["expedition"].read_only = True
            fields["vehicule"].read_only = True
        return fields

    def validate_vehicule(self, vehicule):
        if vehicule.entreprise_id != self.context["request"].user.entreprise.pk:
            raise serializers.ValidationError("Le véhicule doit appartenir à votre entreprise.")
        return vehicule
