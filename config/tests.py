from base64 import b64encode
from datetime import timedelta
from secrets import token_urlsafe
from unittest.mock import patch

from django.urls import reverse
from django.utils import timezone
from rest_framework.authentication import SessionAuthentication
from rest_framework.authtoken.models import Token
from rest_framework.test import APITestCase
from rest_framework_simplejwt.tokens import AccessToken, RefreshToken

from EntreprisesApp.models import Entreprise, Utilisateur
from ExpeditionsApp.api_view import ExpeditionsViewSet
from ExpeditionsApp.models import Expedition
from OffresApp.models import Offre
from VehiculesApp.models import Vehicule


class ApiAuthenticationTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.password = token_urlsafe(24)
        cls.user = Utilisateur.objects.create_user(
            username="chargeur_a", email="chargeur.a@gmail.com", password=cls.password,
        )

    def setUp(self):
        self.credentials = {"username": self.user.username, "password": self.password}
        self.list_url = reverse("expeditions-list")

    def test_resources_require_authentication(self):
        for endpoint in ("api-root", "expeditions-list", "vehicules-list", "offres-list", "entreprises-list"):
            with self.subTest(endpoint=endpoint):
                response = self.client.get(reverse(endpoint))
                self.assertEqual(response.status_code, 401)
                self.assertTrue(response["WWW-Authenticate"].startswith("Bearer"))

    def test_session_first_changes_anonymous_status_to_403(self):
        authentication_classes = ExpeditionsViewSet.authentication_classes
        session_first = [SessionAuthentication] + [
            auth for auth in authentication_classes if auth is not SessionAuthentication
        ]
        with patch.object(ExpeditionsViewSet, "authentication_classes", session_first):
            self.assertEqual(self.client.get(self.list_url).status_code, 403)
        self.assertEqual(self.client.get(self.list_url).status_code, 401)

    def test_basic_authentication(self):
        credential = b64encode(f"{self.user.username}:{self.password}".encode()).decode()
        self.client.credentials(HTTP_AUTHORIZATION=f"Basic {credential}")
        self.assertEqual(self.client.get(self.list_url).status_code, 200)

    def test_browsable_api_session_login(self):
        response = self.client.get(reverse("api-root"), HTTP_ACCEPT="text/html")
        login_url = reverse("rest_framework:login")
        self.assertContains(response, login_url, status_code=401)
        response = self.client.post(login_url, {**self.credentials, "next": reverse("api-root")})
        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.client.get(self.list_url).status_code, 200)

    def test_drf_token_issuance_use_and_revocation(self):
        response = self.client.post(reverse("api-token"), self.credentials, format="json")
        self.assertEqual(response.status_code, 200)
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {response.json()['token']}")
        self.assertEqual(self.client.get(self.list_url).status_code, 200)
        Token.objects.filter(user=self.user).delete()
        self.assertEqual(self.client.get(self.list_url).status_code, 401)

    def test_jwt_issuance_signature_expiration_and_refresh(self):
        response = self.client.post(reverse("api-jwt"), self.credentials, format="json")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        access = AccessToken(data["access"])
        refresh = RefreshToken(data["refresh"])
        self.assertEqual(access["user_id"], self.user.pk)
        self.assertEqual(access["token_type"], "access")
        self.assertEqual(access["exp"] - access["iat"], 15 * 60)
        self.assertEqual(refresh["exp"] - refresh["iat"], 24 * 60 * 60)

        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {data['access']}")
        self.assertEqual(self.client.get(self.list_url).status_code, 200)

        header, payload, signature = data["access"].split(".")
        different_character = "B" if signature[0] == "A" else "A"
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {header}.{payload}.{different_character}{signature[1:]}")
        self.assertEqual(self.client.get(self.list_url).status_code, 401)

        access.set_exp(from_time=timezone.now(), lifetime=-timedelta(minutes=1))
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {access}")
        self.assertEqual(self.client.get(self.list_url).status_code, 401)

        self.client.credentials()
        response = self.client.post(reverse("api-jwt-refresh"), {"refresh": data["refresh"]}, format="json")
        self.assertEqual(response.status_code, 200)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {response.json()['access']}")
        self.assertEqual(self.client.get(self.list_url).status_code, 200)


class ApiAuthorizationTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.shipper = cls.create_company("chargeur_a", "1111111AAM000", Utilisateur.Role.CHARGEUR)
        cls.other_shipper = cls.create_company("chargeur_b", "2222222AAM000", Utilisateur.Role.CHARGEUR)
        cls.carrier = cls.create_company("transporteur_a", "3333333AAM000", Utilisateur.Role.TRANSPORTEUR)
        cls.other_carrier = cls.create_company("transporteur_b", "4444444AAM000", Utilisateur.Role.TRANSPORTEUR)
        cls.admin = Utilisateur.objects.create_user(
            username="admin_a", email="admin.a@gmail.com", role=Utilisateur.Role.ADMIN,
        )
        cls.staff_shipper = cls.shipper.utilisateur
        cls.staff_shipper.is_staff = True
        cls.staff_shipper.save(update_fields=["is_staff"])

        cls.shipment = cls.create_shipment(cls.shipper)
        cls.other_shipment = cls.create_shipment(cls.other_shipper)
        cls.vehicle = cls.create_vehicle(cls.carrier, "TU-API-A")
        cls.other_vehicle = cls.create_vehicle(cls.other_carrier, "TU-API-B")
        cls.offer = cls.create_offer(cls.shipment, cls.vehicle)
        cls.competing_offer = cls.create_offer(cls.shipment, cls.other_vehicle)
        cls.offer_on_other_shipment = cls.create_offer(cls.other_shipment, cls.vehicle)

    @staticmethod
    def create_company(username, fiscal_number, role):
        user = Utilisateur.objects.create_user(username=username, email=f"{username}@gmail.com", role=role)
        return Entreprise.objects.create(
            utilisateur=user, raison_sociale=username, matricule_fiscal=fiscal_number,
            type_entreprise=role, adresse="12 avenue des tests, Tunis, Tunisie",
        )

    @staticmethod
    def create_shipment(company):
        return Expedition.objects.create(
            entreprise=company, ville_depart="Tunis", ville_arrivee="Sfax", poids_kg="100.00",
            date_souhaitee=timezone.localdate(),
        )

    @staticmethod
    def create_vehicle(company, registration):
        return Vehicule.objects.create(
            entreprise=company, immatriculation=registration, type_vehicule=Vehicule.TypeVehicule.FOURGON,
            capacite_kg=2000,
        )

    @staticmethod
    def create_offer(shipment, vehicle):
        return Offre.objects.create(
            expedition=shipment, transporteur=vehicle.entreprise, vehicule=vehicle, prix="200", delai_jours=2,
        )

    def test_vehicle_create_and_write_permissions(self):
        list_url = reverse("vehicules-list")
        data = {"immatriculation": "TU-NOUVEAU", "type_vehicule": "fourgon", "capacite_kg": 2000}
        self.client.force_login(self.shipper.utilisateur)
        self.assertEqual(self.client.get(list_url).status_code, 200)
        self.assertEqual(self.client.post(list_url, data, format="json").status_code, 403)
        self.client.force_login(self.carrier.utilisateur)
        response = self.client.post(list_url, {**data, "entreprise": self.other_carrier.pk}, format="json")
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json()["entreprise"], self.carrier.pk)

        own_url = reverse("vehicules-detail", args=[response.json()["id"]])
        other_url = reverse("vehicules-detail", args=[self.other_vehicle.pk])
        self.assertEqual(self.client.patch(own_url, {"capacite_kg": 1800}, format="json").status_code, 200)
        self.assertEqual(self.client.patch(other_url, {"capacite_kg": 1800}, format="json").status_code, 403)
        self.assertEqual(self.client.delete(other_url).status_code, 403)
        self.assertEqual(self.client.delete(own_url).status_code, 204)
        self.client.force_login(self.admin)
        self.assertEqual(self.client.post(list_url, data, format="json").status_code, 403)
        self.assertEqual(self.client.patch(other_url, {"capacite_kg": 1800}, format="json").status_code, 200)
        self.assertEqual(self.client.delete(other_url).status_code, 204)

    def test_company_resources_are_read_only(self):
        self.client.force_login(self.admin)
        list_url = reverse("entreprises-list")
        detail_url = reverse("entreprises-detail", args=[self.shipper.pk])
        self.assertEqual(self.client.get(list_url).status_code, 200)
        self.assertEqual(self.client.get(detail_url).status_code, 200)
        self.assertEqual(self.client.post(list_url, {}, format="json").status_code, 405)
        self.assertEqual(self.client.patch(detail_url, {}, format="json").status_code, 405)
        self.assertEqual(self.client.delete(detail_url).status_code, 405)

    def test_vehicle_with_an_accepted_offer_cannot_be_deleted(self):
        self.offer.statut = Offre.Statut.ACCEPTEE
        self.offer.save()
        url = reverse("vehicules-detail", args=[self.vehicle.pk])
        for user in (self.carrier.utilisateur, self.admin):
            self.client.force_login(user)
            self.assertEqual(self.client.delete(url).status_code, 404)
        self.assertTrue(Offre.objects.filter(pk=self.offer.pk, statut=Offre.Statut.ACCEPTEE).exists())

    def test_offer_visibility_is_scoped_by_role(self):
        list_url = reverse("offres-list")
        for user, expected in (
            (self.carrier.utilisateur, {self.offer.pk, self.offer_on_other_shipment.pk}),
            (self.other_carrier.utilisateur, {self.competing_offer.pk}),
            (self.shipper.utilisateur, {self.offer.pk, self.competing_offer.pk}),
            (self.other_shipper.utilisateur, {self.offer_on_other_shipment.pk}),
            (self.admin, {self.offer.pk, self.competing_offer.pk, self.offer_on_other_shipment.pk}),
        ):
            with self.subTest(role=user.role, username=user.username):
                self.client.force_login(user)
                response = self.client.get(list_url)
                self.assertEqual(response.status_code, 200)
                self.assertEqual({offer["id"] for offer in response.json()}, expected)

    def test_offer_create_processes_only_the_authenticated_carriers_vehicle(self):
        list_url = reverse("offres-list")
        data = {
            "expedition": self.other_shipment.pk, "vehicule": self.other_vehicle.pk,
            "prix": "300", "delai_jours": 2, "transporteur": self.carrier.pk,
            "statut": Offre.Statut.ACCEPTEE,
        }
        self.client.force_login(self.shipper.utilisateur)
        self.assertEqual(self.client.post(list_url, data, format="json").status_code, 403)
        self.client.force_login(self.other_carrier.utilisateur)
        response = self.client.post(list_url, {**data, "vehicule": self.vehicle.pk}, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertIn("vehicule", response.json())
        response = self.client.post(list_url, data, format="json")
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(response.json()["transporteur"], self.other_carrier.pk)
        self.assertEqual(response.json()["statut"], Offre.Statut.PROPOSEE)

    def test_offer_updates_require_a_transporteur_owner_or_admin(self):
        url = reverse("offres-detail", args=[self.competing_offer.pk])
        data = {"prix": "250", "vehicule": self.vehicle.pk, "expedition": self.other_shipment.pk}
        self.client.force_login(self.carrier.utilisateur)
        self.assertEqual(self.client.get(url).status_code, 404)
        self.assertEqual(self.client.patch(url, data, format="json").status_code, 404)
        self.assertEqual(self.client.delete(url).status_code, 404)
        self.client.force_login(self.staff_shipper)
        self.assertEqual(self.client.get(url).status_code, 200)
        self.assertEqual(self.client.patch(url, data, format="json").status_code, 403)
        self.assertEqual(self.client.delete(url).status_code, 403)
        self.client.force_login(self.other_carrier.utilisateur)
        response = self.client.patch(url, data, format="json")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["prix"], "250.00")
        self.assertEqual(response.json()["vehicule"], self.other_vehicle.pk)
        self.assertEqual(response.json()["expedition"], self.shipment.pk)
        self.client.force_login(self.admin)
        self.assertEqual(self.client.patch(url, {"prix": "275"}, format="json").status_code, 200)
        self.assertEqual(self.client.delete(url).status_code, 204)

    def test_shipment_offers_require_shipper_ownership_or_admin(self):
        url = reverse("expeditions-offres", args=[self.shipment.pk])
        self.assertEqual(self.client.get(url).status_code, 401)
        for user in (self.carrier.utilisateur, self.other_shipper.utilisateur):
            self.client.force_login(user)
            self.assertEqual(self.client.get(url).status_code, 403)
        for user in (self.shipper.utilisateur, self.admin):
            self.client.force_login(user)
            response = self.client.get(url)
            self.assertEqual(response.status_code, 200)
            self.assertEqual({offer["id"] for offer in response.json()}, {self.offer.pk, self.competing_offer.pk})
