from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers, viewsets

from .permissions import IsOwnerEntrepriseOrAdmin


class ModelValidatedSerializer(serializers.ModelSerializer):
    def save(self, **kwargs):
        try:
            return super().save(**kwargs)
        except DjangoValidationError as error:
            raise serializers.ValidationError(serializers.as_serializer_error(error)) from error


class EntrepriseOwnedViewSet(viewsets.ModelViewSet):
    owner_field = "entreprise"
    owner_actions = frozenset({"update", "partial_update", "destroy"})

    def get_permissions(self):
        permissions = super().get_permissions()
        if self.action == "create":
            permissions.append(self.creation_permission())
        elif self.action in self.owner_actions:
            permissions.append(IsOwnerEntrepriseOrAdmin())
        return permissions

    def perform_create(self, serializer):
        serializer.save(**{self.owner_field: self.request.user.entreprise})
