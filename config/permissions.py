from rest_framework.permissions import BasePermission

from EntreprisesApp.models import Entreprise, Utilisateur


class _IsEntrepriseRole(BasePermission):
    def has_permission(self, request, view):
        user = request.user
        if not user.is_authenticated or user.role != self.role:
            return False

        entreprise = getattr(user, "entreprise", None)
        return entreprise is not None and entreprise.type_entreprise == self.type_entreprise


class IsChargeur(_IsEntrepriseRole):
    role = Utilisateur.Role.CHARGEUR
    type_entreprise = Entreprise.TypeEntreprise.CHARGEUR
    message = "Réservé aux chargeurs rattachés à une entreprise de type chargeur."


class IsTransporteur(_IsEntrepriseRole):
    role = Utilisateur.Role.TRANSPORTEUR
    type_entreprise = Entreprise.TypeEntreprise.TRANSPORTEUR
    message = "Réservé aux transporteurs rattachés à une entreprise de type transporteur."


class IsOwnerEntrepriseOrAdmin(BasePermission):
    message = "Cette action est réservée à l’entreprise propriétaire ou à un administrateur."

    def has_object_permission(self, request, view, obj):
        user = request.user
        if not user.is_authenticated:
            return False
        if user.role == Utilisateur.Role.ADMIN:
            return True
        if not view.creation_permission().has_permission(request, view):
            return False

        return getattr(obj, f"{view.owner_field}_id") == user.entreprise.pk
