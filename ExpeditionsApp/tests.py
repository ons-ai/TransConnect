from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APITestCase

from EntreprisesApp.models import Entreprise, Utilisateur
from .models import Expedition


class ExpeditionsAPITests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.shipper = cls.create_company("chargeur_a", "1111111AAM000", Entreprise.TypeEntreprise.CHARGEUR)
        cls.other_shipper = cls.create_company("chargeur_b", "2222222AAM000", Entreprise.TypeEntreprise.CHARGEUR)
        cls.carrier = cls.create_company("transporteur_a", "3333333AAM000", Entreprise.TypeEntreprise.TRANSPORTEUR)
        cls.admin = Utilisateur.objects.create_user(
            username="admin_a", email="admin.a@gmail.com", role=Utilisateur.Role.ADMIN,
        )

    @staticmethod
    def create_company(username, fiscal_number, company_type):
        user = Utilisateur.objects.create_user(username=username, email=f"{username}@gmail.com", role=company_type)
        return Entreprise.objects.create(
            utilisateur=user,
            raison_sociale=username,
            matricule_fiscal=fiscal_number,
            type_entreprise=company_type,
            adresse="12 avenue des tests, Tunis, Tunisie",
        )

    def setUp(self):
        self.list_url = reverse("expeditions-list")
        self.shipment_data = {
            "ville_depart": "Tunis",
            "ville_arrivee": "Sfax",
            "poids_kg": "0.01",
            "date_souhaitee": timezone.localdate().isoformat(),
        }

    def test_authenticated_list_only_shows_published_shipments(self):
        published = Expedition.objects.create(entreprise=self.shipper, **self.shipment_data)
        Expedition.objects.create(
            entreprise=self.shipper, statut=Expedition.Statut.ANNULEE, **self.shipment_data
        )

        self.client.force_login(self.shipper.utilisateur)
        response = self.client.get(self.list_url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual([shipment["id"] for shipment in response.json()], [published.pk])
        detail = self.client.get(reverse("expeditions-detail", args=[published.pk]))
        self.assertEqual(detail.status_code, 200)
        self.assertEqual(detail.json()["reference"], published.reference)

    def test_shipper_can_create_update_and_delete_own_shipment(self):
        self.client.force_login(self.shipper.utilisateur)
        response = self.client.post(
            self.list_url,
            {**self.shipment_data, "entreprise": self.other_shipper.pk, "statut": Expedition.Statut.ANNULEE},
            format="json",
        )
        self.assertEqual(response.status_code, 201, response.data)
        shipment = response.json()
        self.assertEqual(shipment["poids_kg"], "0.01")
        self.assertEqual(shipment["entreprise"], self.shipper.pk)
        self.assertEqual(shipment["statut"], Expedition.Statut.PUBLIEE)
        self.assertTrue(shipment["reference"])

        detail_url = reverse("expeditions-detail", args=[shipment["id"]])
        response = self.client.patch(detail_url, {"poids_kg": "0.00"}, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertIn("poids_kg", response.json())

        response = self.client.patch(
            detail_url,
            {"ville_arrivee": "Sousse", "statut": Expedition.Statut.LIVREE, "entreprise": self.other_shipper.pk},
            format="json",
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["ville_arrivee"], "Sousse")
        self.assertEqual(response.json()["statut"], Expedition.Statut.PUBLIEE)
        self.assertEqual(response.json()["entreprise"], self.shipper.pk)
        self.assertEqual(self.client.delete(detail_url).status_code, 204)
        self.assertFalse(Expedition.objects.filter(pk=shipment["id"]).exists())

    def test_writes_require_a_shipper_and_ownership(self):
        shipment = Expedition.objects.create(entreprise=self.other_shipper, **self.shipment_data)
        detail_url = reverse("expeditions-detail", args=[shipment.pk])

        self.assertEqual(self.client.get(self.list_url).status_code, 401)
        self.client.credentials(HTTP_AUTHORIZATION="Token invalid")
        self.assertEqual(self.client.get(self.list_url).status_code, 401)
        self.client.credentials()
        self.assertEqual(self.client.post(self.list_url, self.shipment_data, format="json").status_code, 401)
        self.assertEqual(self.client.delete(detail_url).status_code, 401)
        self.client.force_login(self.carrier.utilisateur)
        self.assertEqual(self.client.post(self.list_url, self.shipment_data, format="json").status_code, 403)
        self.assertEqual(self.client.delete(detail_url).status_code, 403)
        self.client.force_login(self.shipper.utilisateur)
        self.assertEqual(self.client.patch(detail_url, {"ville_arrivee": "Sousse"}, format="json").status_code, 403)
        self.assertEqual(self.client.delete(detail_url).status_code, 403)

    def test_admin_without_company_can_delete_another_company_shipment(self):
        shipment = Expedition.objects.create(entreprise=self.other_shipper, **self.shipment_data)
        self.client.force_login(self.admin)
        self.assertFalse(self.admin.is_staff)
        self.assertEqual(self.client.delete(reverse("expeditions-detail", args=[shipment.pk])).status_code, 204)
        self.assertFalse(Expedition.objects.filter(pk=shipment.pk).exists())
