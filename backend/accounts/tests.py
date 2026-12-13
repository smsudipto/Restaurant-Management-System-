from io import BytesIO, StringIO
from decimal import Decimal
import tempfile
from datetime import timedelta
import os
from pathlib import Path
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.contrib.auth.admin import UserAdmin as DjangoUserAdmin
from django.contrib.auth.forms import ReadOnlyPasswordHashField
from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import CommandError, call_command
from django.db import IntegrityError, transaction
from django.db.models.deletion import ProtectedError
from django.test import override_settings
from django.utils import timezone
from PIL import Image
from rest_framework.authtoken.models import Token
from rest_framework.test import APITestCase

from .admin import admin_site
from .models import (
    Bill,
    Cart,
    CartItem,
    Category,
    FoodItem,
    Order,
    OrderItem,
    Payment,
    RestaurantTable,
)


User = get_user_model()


def valid_png():
    image = Image.new("RGB", (4, 4), color=(80, 120, 80))
    output = BytesIO()
    image.save(output, format="PNG")
    return output.getvalue()


class AuthenticationApiTests(APITestCase):
    def setUp(self):
        self.customer = User.objects.create_user(
            email="customer@example.com",
            password="A-secure-Password-42!",
            first_name="Casey",
            last_name="Customer",
            role=User.Role.CUSTOMER,
        )
        self.admin = User.objects.create_superuser(
            email="manager@example.com",
            password="A-secure-Password-42!",
        )

    def test_customer_registration_hashes_password_and_returns_safe_profile(self):
        response = self.client.post(
            "/api/register/",
            {
                "full_name": "Taylor Guest",
                "email": "taylor@example.com",
                "password": "Another-Strong-Password-91!",
                "confirm_password": "Another-Strong-Password-91!",
            },
            format="json",
        )

        self.assertEqual(response.status_code, 201)
        user = User.objects.get(email="taylor@example.com")
        self.assertEqual(user.role, User.Role.CUSTOMER)
        self.assertTrue(user.check_password("Another-Strong-Password-91!"))
        self.assertNotIn("password", response.data)
        self.assertNotIn("password_hash", response.data)
        self.assertEqual(response.data["full_name"], "Taylor Guest")

    def test_registration_rejects_duplicate_and_invalid_emails(self):
        duplicate = self.client.post(
            "/api/register/",
            {
                "full_name": "Different Person",
                "email": "CUSTOMER@example.com",
                "password": "Another-Strong-Password-91!",
                "confirm_password": "Another-Strong-Password-91!",
            },
            format="json",
        )
        invalid = self.client.post(
            "/api/register/",
            {
                "full_name": "Different Person",
                "email": "not-an-email",
                "password": "Another-Strong-Password-91!",
                "confirm_password": "Another-Strong-Password-91!",
            },
            format="json",
        )

        self.assertEqual(duplicate.status_code, 400)
        self.assertIn("email", duplicate.data)
        self.assertEqual(invalid.status_code, 400)

    def test_registration_rejects_missing_required_fields(self):
        response = self.client.post("/api/register/", {}, format="json")

        self.assertEqual(response.status_code, 400)
        for field in ("full_name", "email", "password", "confirm_password"):
            self.assertIn(field, response.data)

    def test_registration_rejects_weak_mismatched_and_admin_registration(self):
        weak = self.client.post(
            "/api/register/",
            {
                "full_name": "Weak Person",
                "email": "weak@example.com",
                "password": "123",
                "confirm_password": "123",
            },
            format="json",
        )
        mismatch = self.client.post(
            "/api/register/",
            {
                "full_name": "Mismatch Person",
                "email": "mismatch@example.com",
                "password": "A-secure-Password-42!",
                "confirm_password": "A-different-Password-42!",
            },
            format="json",
        )
        admin_role = self.client.post(
            "/api/register/",
            {
                "full_name": "Attacker",
                "email": "attacker@example.com",
                "password": "Another-Strong-Password-91!",
                "confirm_password": "Another-Strong-Password-91!",
                "role": "admin",
            },
            format="json",
        )

        self.assertEqual(weak.status_code, 400)
        self.assertEqual(mismatch.status_code, 400)
        self.assertEqual(admin_role.status_code, 400)
        self.assertFalse(User.objects.filter(email="attacker@example.com").exists())

    def test_login_returns_token_for_valid_credentials_and_generic_failure(self):
        valid = self.client.post(
            "/api/login/",
            {"email": self.customer.email.upper(), "password": "A-secure-Password-42!"},
            format="json",
        )
        invalid = self.client.post(
            "/api/login/",
            {"email": self.customer.email, "password": "incorrect"},
            format="json",
        )
        unknown = self.client.post(
            "/api/login/",
            {"email": "unknown@example.com", "password": "A-secure-Password-42!"},
            format="json",
        )

        self.assertEqual(valid.status_code, 200)
        self.assertIn("token", valid.data)
        self.assertEqual(valid.data["user"]["role"], User.Role.CUSTOMER)
        self.assertEqual(invalid.status_code, 401)
        self.assertEqual(invalid.data["detail"], "Unable to sign in with those credentials.")
        self.assertEqual(unknown.status_code, 401)
        self.assertEqual(unknown.data["detail"], invalid.data["detail"])

    def test_login_rejects_missing_credentials_as_bad_request(self):
        response = self.client.post(
            "/api/login/",
            {"email": self.customer.email},
            format="json",
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("password", response.data)

    def test_inactive_user_cannot_log_in(self):
        self.customer.is_active = False
        self.customer.save(update_fields=["is_active"])

        response = self.client.post(
            "/api/login/",
            {"email": self.customer.email, "password": "A-secure-Password-42!"},
            format="json",
        )

        self.assertEqual(response.status_code, 401)
        self.assertIn("Unable to sign in", str(response.data))

    def test_logout_revokes_token(self):
        token = Token.objects.create(user=self.customer)
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {token.key}")

        logout = self.client.post("/api/logout/")
        profile = self.client.get("/api/profile/")
        repeated_logout = self.client.post("/api/logout/")

        self.assertEqual(logout.status_code, 204)
        self.assertFalse(Token.objects.filter(key=token.key).exists())
        self.assertEqual(profile.status_code, 401)
        self.assertEqual(repeated_logout.status_code, 401)

    def test_expired_token_is_rejected_and_revoked(self):
        token = Token.objects.create(user=self.customer)
        token.created = timezone.now() - timedelta(hours=25)
        token.save(update_fields=["created"])
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {token.key}")

        response = self.client.get("/api/profile/")

        self.assertEqual(response.status_code, 401)
        self.assertFalse(Token.objects.filter(key=token.key).exists())

    def test_login_replaces_an_existing_expired_token(self):
        expired_token = Token.objects.create(user=self.customer)
        expired_token.created = timezone.now() - timedelta(hours=25)
        expired_token.save(update_fields=["created"])

        response = self.client.post(
            "/api/login/",
            {"email": self.customer.email, "password": "A-secure-Password-42!"},
            format="json",
        )

        self.assertEqual(response.status_code, 200)
        self.assertNotEqual(response.data["token"], expired_token.key)
        self.assertFalse(Token.objects.filter(pk=expired_token.pk).exists())
        self.assertEqual(Token.objects.get(user=self.customer).key, response.data["token"])

    def test_profile_requires_authentication_and_only_returns_current_user(self):
        unauthenticated = self.client.get("/api/profile/")
        self.assertEqual(unauthenticated.status_code, 401)

        token = Token.objects.create(user=self.customer)
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {token.key}")
        response = self.client.get(f"/api/profile/?user_id={self.admin.id}")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["email"], self.customer.email)
        self.assertNotIn("password", response.data)

    def test_role_permissions_reject_customer_from_admin_and_allow_admin(self):
        customer_token = Token.objects.create(user=self.customer)
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {customer_token.key}")
        customer_response = self.client.get("/api/admin/access-check/")

        admin_token = Token.objects.create(user=self.admin)
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {admin_token.key}")
        admin_response = self.client.get("/api/admin/access-check/")

        self.assertEqual(customer_response.status_code, 403)
        self.assertEqual(admin_response.status_code, 200)

    def test_customer_can_access_customer_authorized_endpoint(self):
        token = Token.objects.create(user=self.customer)
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {token.key}")

        response = self.client.get("/api/customer/access-check/")

        self.assertEqual(response.status_code, 200)

    def test_admin_is_not_a_customer(self):
        token = Token.objects.create(user=self.admin)
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {token.key}")

        response = self.client.get("/api/customer/access-check/")

        self.assertEqual(response.status_code, 403)

    def test_customer_role_cannot_enter_django_admin_even_if_staff_flag_is_set(self):
        self.customer.is_staff = True
        self.customer.save(update_fields=["is_staff"])
        self.client.force_login(self.customer)

        response = self.client.get("/admin/")

        self.assertEqual(response.status_code, 302)


class CategoryApiTests(APITestCase):
    def setUp(self):
        self.customer = User.objects.create_user(
            email="category-customer@example.com",
            password="A-secure-Password-42!",
            role=User.Role.CUSTOMER,
        )
        self.admin = User.objects.create_superuser(
            email="category-manager@example.com",
            password="A-secure-Password-42!",
        )
        self.category = Category.objects.create(name="Pizza")
        self.client.credentials(
            HTTP_AUTHORIZATION=f"Token {Token.objects.create(user=self.admin).key}"
        )

    def test_admin_can_list_create_update_and_delete_categories(self):
        listing = self.client.get("/api/categories/")
        creation = self.client.post(
            "/api/categories/", {"name": "  Desserts  "}, format="json"
        )
        category_id = creation.data["id"]
        update = self.client.patch(
            f"/api/categories/{category_id}/",
            {"name": "Sweets"},
            format="json",
        )
        deletion = self.client.delete(f"/api/categories/{category_id}/")

        self.assertEqual(listing.status_code, 200)
        self.assertEqual(creation.status_code, 201)
        self.assertEqual(creation.data["name"], "Desserts")
        self.assertEqual(update.status_code, 200)
        self.assertEqual(update.data["name"], "Sweets")
        self.assertEqual(deletion.status_code, 204)
        self.assertFalse(Category.objects.filter(pk=category_id).exists())

    def test_duplicate_names_are_rejected_case_insensitively(self):
        response = self.client.post(
            "/api/categories/", {"name": "pIZZa"}, format="json"
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("already exists", str(response.data["name"]))

    def test_update_rejects_a_duplicate_name_case_insensitively(self):
        other_category = Category.objects.create(name="Burgers")
        response = self.client.patch(
            f"/api/categories/{other_category.pk}/",
            {"name": "pIZZa"},
            format="json",
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("already exists", str(response.data["name"]))
        other_category.refresh_from_db()
        self.assertEqual(other_category.name, "Burgers")

    def test_empty_category_name_is_rejected(self):
        response = self.client.post(
            "/api/categories/", {"name": "   "}, format="json"
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("name", response.data)

    def test_invalid_category_id_returns_not_found(self):
        response = self.client.get("/api/categories/999999/")

        self.assertEqual(response.status_code, 404)

    def test_category_operations_require_admin_authentication(self):
        self.client.credentials()
        unauthenticated = self.client.post(
            "/api/categories/", {"name": "Drinks"}, format="json"
        )
        self.assertEqual(unauthenticated.status_code, 401)

        token = Token.objects.create(user=self.customer)
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {token.key}")
        customer_list = self.client.get("/api/categories/")
        customer_create = self.client.post(
            "/api/categories/", {"name": "Drinks"}, format="json"
        )
        customer_update = self.client.patch(
            f"/api/categories/{self.category.pk}/",
            {"name": "Meals"},
            format="json",
        )
        customer_delete = self.client.delete(
            f"/api/categories/{self.category.pk}/"
        )

        self.assertEqual(customer_list.status_code, 200)
        self.assertEqual(customer_create.status_code, 403)
        self.assertEqual(customer_update.status_code, 403)
        self.assertEqual(customer_delete.status_code, 403)
        self.assertTrue(Category.objects.filter(pk=self.category.pk).exists())

    def test_protected_category_deletion_returns_conflict(self):
        with patch.object(
            Category,
            "delete",
            side_effect=ProtectedError("category is referenced", []),
        ):
            response = self.client.delete(f"/api/categories/{self.category.pk}/")

        self.assertEqual(response.status_code, 409)
        self.assertIn("cannot be deleted", response.data["detail"])
        self.assertTrue(Category.objects.filter(pk=self.category.pk).exists())

    def test_customer_and_public_users_can_read_categories_but_not_write(self):
        self.client.credentials()
        public_list = self.client.get("/api/categories/")
        public_write = self.client.post(
            "/api/categories/", {"name": "Drinks"}, format="json"
        )

        customer_token = Token.objects.create(user=self.customer)
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {customer_token.key}")
        customer_list = self.client.get("/api/categories/")
        customer_write = self.client.post(
            "/api/categories/", {"name": "Drinks"}, format="json"
        )

        self.assertEqual(public_list.status_code, 200)
        self.assertEqual(public_write.status_code, 401)
        self.assertEqual(customer_list.status_code, 200)
        self.assertEqual(customer_write.status_code, 403)


class FoodApiTests(APITestCase):
    def setUp(self):
        self.media_dir = tempfile.TemporaryDirectory()
        media_settings = override_settings(MEDIA_ROOT=self.media_dir.name)
        media_settings.enable()
        self.addCleanup(media_settings.disable)
        self.addCleanup(self.media_dir.cleanup)

        self.customer = User.objects.create_user(
            email="food-customer@example.com",
            password="A-secure-Password-42!",
            role=User.Role.CUSTOMER,
        )
        self.admin = User.objects.create_superuser(
            email="food-manager@example.com",
            password="A-secure-Password-42!",
        )
        self.pizza_category = Category.objects.create(name="Pizza")
        self.drinks_category = Category.objects.create(name="Drinks")
        for category_name in ("Fast Food", "Burger", "Rice and Meals", "Desserts"):
            Category.objects.create(name=category_name)
        self.available_food = self.create_food("Garden Pizza", True)
        self.unavailable_food = self.create_food("Seasonal Pizza", False)
        self.admin_token = Token.objects.create(user=self.admin)
        self.client.credentials(
            HTTP_AUTHORIZATION=f"Token {self.admin_token.key}"
        )

    def create_food(self, name, is_available, category=None):
        return FoodItem.objects.create(
            name=name,
            description=f"Freshly prepared {name.lower()}.",
            image=SimpleUploadedFile(
                f"{name.lower().replace(' ', '-')}.png",
                valid_png(),
                content_type="image/png",
            ),
            category=category or self.pizza_category,
            price="12.50",
            is_available=is_available,
        )

    def food_payload(self, **overrides):
        payload = {
            "name": "Orange Juice",
            "description": "Freshly squeezed and served chilled.",
            "category": self.drinks_category.pk,
            "price": "4.25",
            "is_available": True,
            "image": SimpleUploadedFile(
                "orange-juice.png",
                valid_png(),
                content_type="image/png",
            ),
        }
        payload.update(overrides)
        return payload

    def test_admin_can_create_upload_update_and_delete_food(self):
        created = self.client.post(
            "/api/foods/", self.food_payload(), format="multipart"
        )

        self.assertEqual(created.status_code, 201)
        self.assertEqual(created.data["category_name"], "Drinks")
        self.assertIn("/media/food_images/", created.data["image"])
        food_id = created.data["id"]

        updated = self.client.patch(
            f"/api/foods/{food_id}/",
            {"name": "Fresh Orange Juice", "price": "4.75"},
            format="multipart",
        )
        self.assertEqual(updated.status_code, 200)
        self.assertEqual(updated.data["name"], "Fresh Orange Juice")
        self.assertEqual(updated.data["price"], "4.75")

        deleted = self.client.delete(f"/api/foods/{food_id}/")
        self.assertEqual(deleted.status_code, 204)
        self.assertFalse(FoodItem.objects.filter(pk=food_id).exists())

    def test_admin_can_list_all_food_and_filter_by_availability_category_and_name(self):
        listing = self.client.get("/api/foods/")
        unavailable = self.client.get("/api/foods/?is_available=false")
        category_search = self.client.get(
            f"/api/foods/?category={self.pizza_category.pk}&search=season"
        )

        self.assertEqual(listing.status_code, 200)
        self.assertEqual(len(listing.data), 2)
        self.assertEqual(len(unavailable.data), 1)
        self.assertFalse(unavailable.data[0]["is_available"])
        self.assertEqual([item["name"] for item in category_search.data], ["Seasonal Pizza"])

    def test_admin_can_read_unavailable_food_details_and_change_availability(self):
        details = self.client.get(f"/api/foods/{self.unavailable_food.pk}/")
        availability = self.client.patch(
            f"/api/foods/{self.unavailable_food.pk}/availability/",
            {"is_available": True},
            format="json",
        )

        self.assertEqual(details.status_code, 200)
        self.assertFalse(details.data["is_available"])
        self.assertEqual(availability.status_code, 200)
        self.assertTrue(availability.data["is_available"])
        self.unavailable_food.refresh_from_db()
        self.assertTrue(self.unavailable_food.is_available)

    def test_customers_and_public_users_only_see_available_food(self):
        self.client.credentials()
        public_list = self.client.get("/api/foods/")
        public_unavailable_details = self.client.get(
            f"/api/foods/{self.unavailable_food.pk}/"
        )

        customer_token = Token.objects.create(user=self.customer)
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {customer_token.key}")
        customer_list = self.client.get(
            f"/api/foods/?search=season&category={self.pizza_category.pk}"
        )
        customer_available_details = self.client.get(
            f"/api/foods/{self.available_food.pk}/"
        )
        customer_unavailable_details = self.client.get(
            f"/api/foods/{self.unavailable_food.pk}/"
        )

        self.assertEqual(public_list.status_code, 200)
        self.assertEqual([item["name"] for item in public_list.data], ["Garden Pizza"])
        self.assertEqual(public_unavailable_details.status_code, 404)
        self.assertEqual(customer_list.status_code, 200)
        self.assertEqual(customer_list.data, [])
        self.assertEqual(customer_available_details.status_code, 200)
        self.assertEqual(customer_unavailable_details.status_code, 404)

    def test_customers_cannot_create_update_delete_or_change_availability(self):
        customer_token = Token.objects.create(user=self.customer)
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {customer_token.key}")

        create = self.client.post(
            "/api/foods/", self.food_payload(), format="multipart"
        )
        update = self.client.patch(
            f"/api/foods/{self.available_food.pk}/",
            {"name": "Changed"},
            format="json",
        )
        delete = self.client.delete(f"/api/foods/{self.available_food.pk}/")
        availability = self.client.patch(
            f"/api/foods/{self.available_food.pk}/availability/",
            {"is_available": False},
            format="json",
        )

        self.assertEqual(create.status_code, 403)
        self.assertEqual(update.status_code, 403)
        self.assertEqual(delete.status_code, 403)
        self.assertEqual(availability.status_code, 403)
        self.assertTrue(FoodItem.objects.filter(pk=self.available_food.pk).exists())

    def test_unauthenticated_users_cannot_write_food(self):
        self.client.credentials()
        response = self.client.post(
            "/api/foods/", self.food_payload(), format="multipart"
        )
        self.assertEqual(response.status_code, 401)

    def test_invalid_food_fields_and_image_are_rejected(self):
        invalid_price = self.client.post(
            "/api/foods/",
            self.food_payload(price="0"),
            format="multipart",
        )
        missing_name = self.client.post(
            "/api/foods/",
            self.food_payload(name="  "),
            format="multipart",
        )
        invalid_category = self.client.post(
            "/api/foods/",
            self.food_payload(category=999999),
            format="multipart",
        )
        invalid_image = self.client.post(
            "/api/foods/",
            self.food_payload(
                image=SimpleUploadedFile(
                    "not-an-image.png",
                    b"not an image",
                    content_type="image/png",
                )
            ),
            format="multipart",
        )

        self.assertEqual(invalid_price.status_code, 400)
        self.assertIn("price", invalid_price.data)
        self.assertEqual(missing_name.status_code, 400)
        self.assertIn("name", missing_name.data)
        self.assertEqual(invalid_category.status_code, 400)
        self.assertIn("category", invalid_category.data)
        self.assertEqual(invalid_image.status_code, 400)
        self.assertIn("image", invalid_image.data)

    def test_customer_filter_cannot_expose_unavailable_food(self):
        customer_token = Token.objects.create(user=self.customer)
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {customer_token.key}")

        response = self.client.get("/api/foods/?is_available=false")

        self.assertEqual(response.status_code, 200)
        self.assertTrue(all(item["is_available"] for item in response.data))

    @patch("accounts.management.commands.seed_demo_foods.urlopen")
    def test_demo_seed_command_is_optional_and_idempotent(self, mock_urlopen):
        class FakeImageResponse:
            def __enter__(self):
                return self

            def __exit__(self, exc_type, exc_value, traceback):
                return False

            def read(self, limit):
                return valid_png()

        mock_urlopen.return_value = FakeImageResponse()
        existing_count = FoodItem.objects.count()
        call_command("seed_demo_foods", stdout=StringIO())

        self.assertEqual(FoodItem.objects.count(), existing_count + 15)
        self.assertEqual(mock_urlopen.call_count, 15)

        call_command("seed_demo_foods", stdout=StringIO())

        self.assertEqual(FoodItem.objects.count(), existing_count + 15)
        self.assertEqual(mock_urlopen.call_count, 15)


class RestaurantTableApiTests(APITestCase):
    def setUp(self):
        self.customer = User.objects.create_user(
            email="table-customer@example.com",
            password="A-secure-Password-42!",
            role=User.Role.CUSTOMER,
        )
        self.admin = User.objects.create_superuser(
            email="table-manager@example.com",
            password="A-secure-Password-42!",
        )
        self.table = RestaurantTable.objects.create(
            table_number="T-01",
            seating_capacity=2,
        )
        self.admin_token = Token.objects.create(user=self.admin)
        self.client.credentials(
            HTTP_AUTHORIZATION=f"Token {self.admin_token.key}"
        )

    def test_admin_can_create_list_view_update_and_delete_tables(self):
        listing = self.client.get("/api/tables/")
        creation = self.client.post(
            "/api/tables/",
            {"table_number": " T-02 ", "seating_capacity": 4},
            format="json",
        )

        self.assertEqual(listing.status_code, 200)
        self.assertEqual(creation.status_code, 201)
        self.assertEqual(creation.data["table_number"], "T-02")
        self.assertEqual(creation.data["status"], RestaurantTable.Status.AVAILABLE)
        table_id = creation.data["id"]

        details = self.client.get(f"/api/tables/{table_id}/")
        update = self.client.patch(
            f"/api/tables/{table_id}/",
            {"table_number": "T-02A", "seating_capacity": 6},
            format="json",
        )
        deletion = self.client.delete(f"/api/tables/{table_id}/")

        self.assertEqual(details.status_code, 200)
        self.assertEqual(details.data["seating_capacity"], 4)
        self.assertEqual(update.status_code, 200)
        self.assertEqual(update.data["table_number"], "T-02A")
        self.assertEqual(update.data["seating_capacity"], 6)
        self.assertEqual(deletion.status_code, 204)
        self.assertFalse(RestaurantTable.objects.filter(pk=table_id).exists())

    def test_admin_can_set_each_allowed_status(self):
        for table_status in RestaurantTable.Status.values:
            response = self.client.patch(
                f"/api/tables/{self.table.pk}/status/",
                {"status": table_status},
                format="json",
            )

            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.data["status"], table_status)
            self.table.refresh_from_db()
            self.assertEqual(self.table.status, table_status)

    def test_available_tables_are_customer_only_and_hide_unavailable_tables(self):
        occupied = RestaurantTable.objects.create(
            table_number="T-occupied",
            seating_capacity=2,
            status=RestaurantTable.Status.OCCUPIED,
        )
        RestaurantTable.objects.create(
            table_number="T-reserved",
            seating_capacity=2,
            status=RestaurantTable.Status.RESERVED,
        )
        self.client.credentials()
        anonymous = self.client.get("/api/tables/available/")

        self.client.credentials(
            HTTP_AUTHORIZATION=f"Token {self.admin_token.key}"
        )
        admin = self.client.get("/api/tables/available/")

        customer_token = Token.objects.create(user=self.customer)
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {customer_token.key}")
        customer = self.client.get("/api/tables/available/")

        self.assertEqual(anonymous.status_code, 401)
        self.assertEqual(admin.status_code, 403)
        self.assertEqual(customer.status_code, 200)
        self.assertEqual(
            [table["id"] for table in customer.data],
            [self.table.pk],
        )
        self.assertNotIn(occupied.pk, [table["id"] for table in customer.data])

    def test_duplicate_and_empty_table_numbers_are_rejected(self):
        duplicate = self.client.post(
            "/api/tables/",
            {"table_number": "T-01", "seating_capacity": 4},
            format="json",
        )
        case_duplicate = self.client.post(
            "/api/tables/",
            {"table_number": "  t-01 ", "seating_capacity": 4},
            format="json",
        )
        empty = self.client.post(
            "/api/tables/",
            {"table_number": "  ", "seating_capacity": 4},
            format="json",
        )

        self.assertEqual(duplicate.status_code, 400)
        self.assertIn("table_number", duplicate.data)
        self.assertEqual(case_duplicate.status_code, 400)
        self.assertIn("table_number", case_duplicate.data)
        self.assertEqual(empty.status_code, 400)
        self.assertIn("table_number", empty.data)

    def test_zero_and_negative_seating_capacity_are_rejected(self):
        zero = self.client.post(
            "/api/tables/",
            {"table_number": "T-03", "seating_capacity": 0},
            format="json",
        )
        negative = self.client.post(
            "/api/tables/",
            {"table_number": "T-04", "seating_capacity": -2},
            format="json",
        )

        self.assertEqual(zero.status_code, 400)
        self.assertIn("seating_capacity", zero.data)
        self.assertEqual(negative.status_code, 400)
        self.assertIn("seating_capacity", negative.data)

    def test_model_full_clean_reports_invalid_capacity_as_validation_error(self):
        invalid_table = RestaurantTable(
            table_number="T-invalid",
            seating_capacity="not-a-number",
        )

        with self.assertRaises(DjangoValidationError) as error:
            invalid_table.full_clean()

        self.assertIn("seating_capacity", error.exception.message_dict)

    def test_invalid_status_is_rejected_by_create_update_and_status_endpoint(self):
        create = self.client.post(
            "/api/tables/",
            {
                "table_number": "T-05",
                "seating_capacity": 4,
                "status": "cleaning",
            },
            format="json",
        )
        update = self.client.patch(
            f"/api/tables/{self.table.pk}/",
            {"status": "cleaning"},
            format="json",
        )
        status_change = self.client.patch(
            f"/api/tables/{self.table.pk}/status/",
            {"status": "cleaning"},
            format="json",
        )

        self.assertEqual(create.status_code, 400)
        self.assertIn("status", create.data)
        self.assertEqual(update.status_code, 400)
        self.assertIn("status", update.data)
        self.assertEqual(status_change.status_code, 400)
        self.assertIn("status", status_change.data)

    def test_invalid_table_ids_return_not_found(self):
        details = self.client.get("/api/tables/999999/")
        update = self.client.patch(
            "/api/tables/999999/",
            {"seating_capacity": 4},
            format="json",
        )
        status_change = self.client.patch(
            "/api/tables/999999/status/",
            {"status": RestaurantTable.Status.RESERVED},
            format="json",
        )

        self.assertEqual(details.status_code, 404)
        self.assertEqual(update.status_code, 404)
        self.assertEqual(status_change.status_code, 404)

    def test_protected_table_deletion_returns_conflict(self):
        with patch.object(
            RestaurantTable,
            "delete",
            side_effect=ProtectedError("table is referenced", []),
        ):
            response = self.client.delete(f"/api/tables/{self.table.pk}/")

        self.assertEqual(response.status_code, 409)
        self.assertIn("cannot be deleted", response.data["detail"])
        self.assertTrue(RestaurantTable.objects.filter(pk=self.table.pk).exists())

    def test_table_management_requires_admin_permissions(self):
        self.client.credentials()
        unauthenticated_list = self.client.get("/api/tables/")
        unauthenticated_create = self.client.post(
            "/api/tables/",
            {"table_number": "T-06", "seating_capacity": 4},
            format="json",
        )

        customer_token = Token.objects.create(user=self.customer)
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {customer_token.key}")
        customer_list = self.client.get("/api/tables/")
        customer_details = self.client.get(f"/api/tables/{self.table.pk}/")
        customer_create = self.client.post(
            "/api/tables/",
            {"table_number": "T-07", "seating_capacity": 4},
            format="json",
        )
        customer_update = self.client.patch(
            f"/api/tables/{self.table.pk}/",
            {"seating_capacity": 6},
            format="json",
        )
        customer_delete = self.client.delete(f"/api/tables/{self.table.pk}/")
        customer_status = self.client.patch(
            f"/api/tables/{self.table.pk}/status/",
            {"status": RestaurantTable.Status.OCCUPIED},
            format="json",
        )

        self.assertEqual(unauthenticated_list.status_code, 401)
        self.assertEqual(unauthenticated_create.status_code, 401)
        self.assertEqual(customer_list.status_code, 403)
        self.assertEqual(customer_details.status_code, 403)
        self.assertEqual(customer_create.status_code, 403)
        self.assertEqual(customer_update.status_code, 403)
        self.assertEqual(customer_delete.status_code, 403)
        self.assertEqual(customer_status.status_code, 403)
        self.assertTrue(RestaurantTable.objects.filter(pk=self.table.pk).exists())


class SeedDataCommandTests(APITestCase):
    def test_seed_data_is_idempotent_without_images_and_preserves_existing_data(self):
        Category.objects.create(name="pizza")
        existing_table = RestaurantTable.objects.create(
            table_number="table 1",
            seating_capacity=6,
            status=RestaurantTable.Status.OCCUPIED,
        )

        with patch.dict(
            os.environ,
            {
                "SEED_CUSTOMER_EMAIL": "testcustomer@example.com",
                "SEED_CUSTOMER_PASSWORD": "",
            },
        ):
            output = StringIO()
            call_command("seed_data", stdout=output)
            call_command("seed_data", stdout=output)

        self.assertEqual(Category.objects.count(), 6)
        self.assertEqual(FoodItem.objects.count(), 0)
        self.assertEqual(RestaurantTable.objects.count(), 5)
        self.assertIn("FoodItem.image is required", output.getvalue())
        existing_table.refresh_from_db()
        self.assertEqual(existing_table.seating_capacity, 6)
        self.assertEqual(existing_table.status, RestaurantTable.Status.OCCUPIED)


class SeedDemoCommandTests(APITestCase):
    @patch("accounts.management.commands.seed_demo_foods.urlopen")
    def test_seed_demo_creates_accounts_and_sample_restaurant_data(self, mock_urlopen):
        class FakeImageResponse:
            def __enter__(self):
                return self

            def __exit__(self, exc_type, exc_value, traceback):
                return False

            def read(self, limit):
                return valid_png()

        mock_urlopen.return_value = FakeImageResponse()
        environment = {
            "SEED_ADMIN_EMAIL": "demo-admin@example.test",
            "SEED_ADMIN_PASSWORD": "Local-Demo-Admin-Password-42!",
            "SEED_CUSTOMER_EMAIL": "demo-customer@example.test",
            "SEED_CUSTOMER_PASSWORD": "Local-Demo-Customer-Password-42!",
        }
        with tempfile.TemporaryDirectory() as media_dir:
            with override_settings(DEBUG=True, MEDIA_ROOT=media_dir):
                with patch.dict(os.environ, environment, clear=False):
                    call_command("seed_demo", stdout=StringIO())

        admin = User.objects.get(email="demo-admin@example.test")
        customer = User.objects.get(email="demo-customer@example.test")
        self.assertEqual(admin.role, User.Role.ADMIN)
        self.assertTrue(admin.is_superuser)
        self.assertTrue(admin.check_password(environment["SEED_ADMIN_PASSWORD"]))
        self.assertEqual(customer.role, User.Role.CUSTOMER)
        self.assertTrue(
            customer.check_password(environment["SEED_CUSTOMER_PASSWORD"])
        )
        self.assertEqual(Category.objects.count(), 6)
        self.assertEqual(FoodItem.objects.count(), 15)
        self.assertEqual(RestaurantTable.objects.count(), 5)
        self.assertEqual(mock_urlopen.call_count, 15)


class BillingAndPaymentApiTests(APITestCase):
    def setUp(self):
        self.customer = User.objects.create_user(
            email="billing-customer@example.com",
            password="A-secure-Password-42!",
            first_name="Billing",
            last_name="Customer",
            role=User.Role.CUSTOMER,
        )
        self.other_customer = User.objects.create_user(
            email="billing-other@example.com",
            password="A-secure-Password-42!",
            role=User.Role.CUSTOMER,
        )
        self.admin = User.objects.create_superuser(
            email="billing-manager@example.com",
            password="A-secure-Password-42!",
        )
        category = Category.objects.create(name="Billing Foods")
        burger = FoodItem.objects.create(
            name="Chicken Burger",
            description="Test burger",
            image=SimpleUploadedFile("burger.png", valid_png(), content_type="image/png"),
            category=category,
            price=Decimal("250.00"),
        )
        pizza = FoodItem.objects.create(
            name="Pizza",
            description="Test pizza",
            image=SimpleUploadedFile("pizza.png", valid_png(), content_type="image/png"),
            category=category,
            price=Decimal("600.00"),
        )
        self.order = Order.objects.create(
            customer=self.customer,
            subtotal=Decimal("1100.00"),
            total_amount=Decimal("1100.00"),
        )
        OrderItem.objects.create(
            order=self.order,
            food=burger,
            food_name="Chicken Burger",
            quantity=2,
            unit_price=Decimal("250.00"),
        )
        OrderItem.objects.create(
            order=self.order,
            food=pizza,
            food_name="Pizza",
            quantity=1,
            unit_price=Decimal("600.00"),
        )
        self.customer_token = Token.objects.create(user=self.customer)
        self.client.credentials(
            HTTP_AUTHORIZATION=f"Token {self.customer_token.key}"
        )

    def test_generate_bill_uses_historical_items_and_prevents_duplicates(self):
        first = self.client.post(
            f"/api/billing/orders/{self.order.pk}/generate/"
        )
        second = self.client.post(
            f"/api/billing/orders/{self.order.pk}/generate/"
        )

        self.assertEqual(first.status_code, 201)
        self.assertEqual(second.status_code, 200)
        self.assertEqual(Bill.objects.filter(order=self.order).count(), 1)
        self.assertEqual(first.data["subtotal"], "1100.00")
        self.assertEqual(first.data["total_amount"], "1100.00")
        self.assertEqual(first.data["tax_amount"], "0.00")
        self.assertEqual(first.data["items"][0]["unit_price"], "250.00")

    def test_customer_cannot_generate_bill_for_another_customer(self):
        other_token = Token.objects.create(user=self.other_customer)
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {other_token.key}")
        response = self.client.post(
            f"/api/billing/orders/{self.order.pk}/generate/"
        )
        self.assertEqual(response.status_code, 404)

    def test_cancelled_order_cannot_be_billed(self):
        self.order.status = Order.Status.CANCELLED
        self.order.save(update_fields=["status"])
        response = self.client.post(
            f"/api/billing/orders/{self.order.pk}/generate/"
        )
        self.assertEqual(response.status_code, 400)

    def test_bill_detail_is_customer_owned_and_admin_can_read_it(self):
        bill = self.client.post(
            f"/api/billing/orders/{self.order.pk}/generate/"
        ).data
        own = self.client.get(f"/api/billing/{bill['id']}/")
        self.assertEqual(own.status_code, 200)

        other_token = Token.objects.create(user=self.other_customer)
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {other_token.key}")
        denied = self.client.get(f"/api/billing/{bill['id']}/")
        self.assertEqual(denied.status_code, 404)

        admin_token = Token.objects.create(user=self.admin)
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {admin_token.key}")
        admin_detail = self.client.get(f"/api/admin/billing/{bill['id']}/")
        self.assertEqual(admin_detail.status_code, 200)

    def test_all_simulated_methods_pay_from_database_and_fake_fields_are_rejected(self):
        generated = self.client.post(
            f"/api/billing/orders/{self.order.pk}/generate/"
        )
        bill_id = generated.data["id"]

        for method in Payment.PaymentMethod.values:
            fake = self.client.post(
                "/api/payments/",
                {
                    "bill_id": bill_id,
                    "payment_method": method,
                    "amount": "1.00",
                    "status": "paid",
                },
                format="json",
            )
            self.assertEqual(fake.status_code, 400)
            break

        for method in Payment.PaymentMethod.values:
            bill = Bill.objects.filter(pk=bill_id).first()
            if method != Payment.PaymentMethod.CASH:
                separate_order = Order.objects.create(
                    customer=self.customer,
                    subtotal=Decimal("1100.00"),
                    total_amount=Decimal("1100.00"),
                )
                bill = Bill.objects.create(
                    order=separate_order,
                    customer=self.customer,
                    subtotal=Decimal("1100.00"),
                    tax_amount=Decimal("0.00"),
                    discount_amount=Decimal("0.00"),
                    delivery_charge=Decimal("0.00"),
                    total_amount=Decimal("1100.00"),
                )
            payment = self.client.post(
                "/api/payments/",
                {"bill_id": bill.pk, "payment_method": method},
                format="json",
            )
            self.assertEqual(payment.status_code, 201)
            self.assertEqual(payment.data["amount"], "1100.00")
            self.assertEqual(payment.data["status"], "paid")
            self.assertTrue(payment.data["paid_at"])
            duplicate = self.client.post(
                "/api/payments/",
                {"bill_id": bill.pk, "payment_method": method},
                format="json",
            )
            self.assertEqual(duplicate.status_code, 400)

    def test_invalid_method_and_unauthenticated_payment_are_rejected(self):
        bill = Bill.objects.create(
            order=self.order,
            customer=self.customer,
            subtotal=Decimal("1100.00"),
            tax_amount=Decimal("0.00"),
            discount_amount=Decimal("0.00"),
            delivery_charge=Decimal("0.00"),
            total_amount=Decimal("1100.00"),
        )
        invalid = self.client.post(
            "/api/payments/",
            {"bill_id": bill.pk, "payment_method": "bank-transfer"},
            format="json",
        )
        self.assertEqual(invalid.status_code, 400)

        self.client.credentials()
        unauthenticated = self.client.post(
            "/api/payments/",
            {"bill_id": bill.pk, "payment_method": "card"},
            format="json",
        )
        self.assertEqual(unauthenticated.status_code, 401)

    def test_other_customer_cannot_pay_or_view_payment(self):
        bill_response = self.client.post(
            f"/api/billing/orders/{self.order.pk}/generate/"
        )
        bill_id = bill_response.data["id"]
        other_token = Token.objects.create(user=self.other_customer)
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {other_token.key}")
        denied_payment = self.client.post(
            "/api/payments/",
            {"bill_id": bill_id, "payment_method": "card"},
            format="json",
        )
        denied_history = self.client.get("/api/payments/")
        self.assertEqual(denied_payment.status_code, 404)
        self.assertEqual(denied_history.status_code, 200)
        self.assertEqual(denied_history.data["count"], 0)

    def test_admin_can_list_payments_and_customer_can_see_only_own_history(self):
        bill_response = self.client.post(
            f"/api/billing/orders/{self.order.pk}/generate/"
        )
        created = self.client.post(
            "/api/payments/",
            {"bill_id": bill_response.data["id"], "payment_method": "mobile_banking"},
            format="json",
        )
        self.assertEqual(created.status_code, 201)

        own_history = self.client.get("/api/payments/")
        self.assertEqual(own_history.status_code, 200)
        self.assertEqual(own_history.data["count"], 1)

        admin_token = Token.objects.create(user=self.admin)
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {admin_token.key}")
        admin_history = self.client.get("/api/admin/payments/")
        self.assertEqual(admin_history.status_code, 200)
        self.assertEqual(admin_history.data["count"], 1)
        self.assertEqual(admin_history.data["stats"]["paid_payments"], 1)


class SeedDataCommandImageTests(APITestCase):
    def test_seed_data_never_overwrites_an_existing_customer_password(self):
        existing_customer = User.objects.create_user(
            email="testcustomer@example.com",
            password="Existing-Customer-Password-42!",
            role=User.Role.CUSTOMER,
        )

        with patch.dict(
            os.environ,
            {
                "SEED_CUSTOMER_EMAIL": "testcustomer@example.com",
                "SEED_CUSTOMER_PASSWORD": "Different-Seed-Password-42!",
            },
        ):
            call_command("seed_data", stdout=StringIO())

        existing_customer.refresh_from_db()
        self.assertTrue(
            existing_customer.check_password("Existing-Customer-Password-42!")
        )
        self.assertFalse(
            existing_customer.check_password("Different-Seed-Password-42!")
        )

    def test_seed_data_accepts_local_images_and_skips_existing_foods(self):
        image_stems = (
            "chicken-burger",
            "beef-burger",
            "margherita-pizza",
            "chicken-pizza",
            "french-fries",
            "chicken-biryani",
            "fresh-orange-juice",
            "chocolate-cake",
        )
        with tempfile.TemporaryDirectory() as image_dir:
            for stem in image_stems:
                Path(image_dir, f"{stem}.png").write_bytes(valid_png())
            with tempfile.TemporaryDirectory() as media_dir:
                with override_settings(MEDIA_ROOT=media_dir):
                    call_command(
                        "seed_data",
                        food_images_dir=Path(image_dir),
                        stdout=StringIO(),
                    )
                    call_command(
                        "seed_data",
                        food_images_dir=Path(image_dir),
                        stdout=StringIO(),
                    )
                    foods = list(FoodItem.objects.all())
                    self.assertEqual(len(foods), len(image_stems))
                    self.assertTrue(
                        all(Path(food.image.path).is_file() for food in foods)
                    )
                    self.assertTrue(
                        all(food.category_id for food in foods)
                    )

    def test_seed_data_never_overwrites_an_existing_customer_password(self):
        existing_customer = User.objects.create_user(
            email="testcustomer@example.com",
            password="Existing-Customer-Password-42!",
            role=User.Role.CUSTOMER,
        )

        with patch.dict(
            os.environ,
            {
                "SEED_CUSTOMER_EMAIL": "testcustomer@example.com",
                "SEED_CUSTOMER_PASSWORD": "Different-Seed-Password-42!",
            },
        ):
            call_command("seed_data", stdout=StringIO())

        existing_customer.refresh_from_db()
        self.assertTrue(
            existing_customer.check_password("Existing-Customer-Password-42!")
        )
        self.assertFalse(
            existing_customer.check_password("Different-Seed-Password-42!")
        )

    def test_missing_local_food_images_fail_before_creating_seed_records(self):
        with tempfile.TemporaryDirectory() as image_dir:
            with self.assertRaises(CommandError):
                call_command(
                    "seed_data",
                    food_images_dir=Path(image_dir),
                    stdout=StringIO(),
                )

        self.assertEqual(Category.objects.count(), 0)
        self.assertEqual(RestaurantTable.objects.count(), 0)
        self.assertEqual(User.objects.count(), 0)


class DjangoAdminConfigurationTests(APITestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser(
            email="django-admin@example.com",
            password="A-secure-Password-42!",
        )
        self.client.force_login(self.admin)

    def test_all_existing_project_models_are_registered_once(self):
        for model in (
            User,
            Category,
            FoodItem,
            RestaurantTable,
            Cart,
            CartItem,
            Order,
            OrderItem,
        ):
            self.assertIn(model, admin_site._registry)
        self.assertIsInstance(admin_site._registry[User], DjangoUserAdmin)
        self.assertFalse(admin_site._registry[User].has_add_permission(None))

    def test_admin_index_and_model_lists_load_with_search_and_filters(self):
        media_dir = tempfile.TemporaryDirectory()
        media_settings = override_settings(MEDIA_ROOT=media_dir.name)
        media_settings.enable()
        self.addCleanup(media_settings.disable)
        self.addCleanup(media_dir.cleanup)

        category = Category.objects.create(name="Admin Search Category")
        FoodItem.objects.create(
            name="Admin Search Burger",
            description="A test menu item.",
            image=SimpleUploadedFile(
                "admin-burger.png",
                valid_png(),
                content_type="image/png",
            ),
            category=category,
            price="10.00",
        )
        RestaurantTable.objects.create(
            table_number="Admin Reserved Table",
            seating_capacity=4,
            status=RestaurantTable.Status.RESERVED,
        )
        RestaurantTable.objects.create(
            table_number="Admin Available Table",
            seating_capacity=2,
            status=RestaurantTable.Status.AVAILABLE,
        )

        self.assertEqual(self.client.get("/admin/").status_code, 200)
        category_search = self.client.get(
            "/admin/accounts/category/?q=Admin+Search+Category"
        )
        food_search = self.client.get(
            "/admin/accounts/fooditem/?q=Admin+Search+Burger"
        )
        table_filter = self.client.get(
            "/admin/accounts/restauranttable/?status__exact=reserved"
        )

        self.assertEqual(category_search.status_code, 200)
        self.assertContains(category_search, "Admin Search Category")
        self.assertEqual(food_search.status_code, 200)
        self.assertContains(food_search, "Admin Search Burger")
        self.assertContains(food_search, "Admin Search Category")
        self.assertEqual(table_filter.status_code, 200)
        self.assertContains(table_filter, "Admin Reserved Table")
        self.assertNotContains(table_filter, "Admin Available Table")

    def test_order_status_is_editable_in_admin_and_customer_api(self):
        customer = User.objects.create_user(
            email="admin-order-customer@example.com",
            password="A-secure-Password-42!",
            first_name="Admin Order",
            last_name="Customer",
            role=User.Role.CUSTOMER,
        )
        table = RestaurantTable.objects.create(
            table_number="A-17",
            seating_capacity=4,
        )
        order = Order.objects.create(
            customer=customer,
            table=table,
            subtotal=Decimal("125.00"),
            total_amount=Decimal("125.00"),
        )

        listing = self.client.get("/admin/accounts/order/")
        self.assertEqual(listing.status_code, 200)
        self.assertContains(listing, 'name="form-0-status"')
        self.assertContains(listing, "Admin Order Customer")
        self.assertContains(listing, "A-17")
        for value, label in Order.Status.choices:
            self.assertContains(listing, f'value="{value}"')
            self.assertContains(listing, label)

        updated = self.client.post(
            "/admin/accounts/order/",
            {
                "form-TOTAL_FORMS": "1",
                "form-INITIAL_FORMS": "1",
                "form-MIN_NUM_FORMS": "0",
                "form-MAX_NUM_FORMS": "1000",
                "form-0-id": str(order.pk),
                "form-0-status": Order.Status.PREPARING,
                "_save": "Save",
            },
        )
        self.assertEqual(updated.status_code, 302)
        order.refresh_from_db()
        self.assertEqual(order.status, Order.Status.PREPARING)
        table.refresh_from_db()
        self.assertEqual(table.status, RestaurantTable.Status.OCCUPIED)

        customer_token = Token.objects.create(user=customer)
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {customer_token.key}")
        history = self.client.get("/api/orders/")
        details = self.client.get(f"/api/orders/{order.pk}/")
        self.assertEqual(history.status_code, 200)
        self.assertEqual(history.data["results"][0]["status"], Order.Status.PREPARING)
        self.assertEqual(history.data["results"][0]["table_number"], "A-17")
        self.assertEqual(details.status_code, 200)
        self.assertEqual(details.data["status"], Order.Status.PREPARING)
        self.assertEqual(details.data["table_number"], "A-17")


class CartApiTests(APITestCase):
    def setUp(self):
        self.media_dir = tempfile.TemporaryDirectory()
        media_settings = override_settings(MEDIA_ROOT=self.media_dir.name)
        media_settings.enable()
        self.addCleanup(media_settings.disable)
        self.addCleanup(self.media_dir.cleanup)

        self.customer = User.objects.create_user(
            email="cart-customer@example.com",
            password="A-secure-Password-42!",
            role=User.Role.CUSTOMER,
        )
        self.other_customer = User.objects.create_user(
            email="other-cart-customer@example.com",
            password="A-secure-Password-42!",
            role=User.Role.CUSTOMER,
        )
        self.admin = User.objects.create_superuser(
            email="cart-admin@example.com",
            password="A-secure-Password-42!",
        )
        category = Category.objects.create(name="Cart Category")
        self.food = self.create_food("Cart Burger", category, "12.50", True)
        self.second_food = self.create_food("Cart Fries", category, "7.25", True)
        self.unavailable_food = self.create_food(
            "Unavailable Meal",
            category,
            "10.00",
            False,
        )
        self.customer_token = Token.objects.create(user=self.customer)
        self.other_token = Token.objects.create(user=self.other_customer)
        self.admin_token = Token.objects.create(user=self.admin)
        self.use_customer()

    def create_food(self, name, category, price, is_available):
        return FoodItem.objects.create(
            name=name,
            description=f"Description for {name}.",
            image=SimpleUploadedFile(
                f"{name.lower().replace(' ', '-')}.png",
                valid_png(),
                content_type="image/png",
            ),
            category=category,
            price=price,
            is_available=is_available,
        )

    def use_customer(self):
        self.client.credentials(
            HTTP_AUTHORIZATION=f"Token {self.customer_token.key}"
        )

    def test_authenticated_customers_get_separate_carts(self):
        first_cart = self.client.get("/api/cart/")
        self.client.credentials(
            HTTP_AUTHORIZATION=f"Token {self.other_token.key}"
        )
        second_cart = self.client.get("/api/cart/")

        self.assertEqual(first_cart.status_code, 200)
        self.assertEqual(second_cart.status_code, 200)
        self.assertNotEqual(first_cart.data["id"], second_cart.data["id"])
        self.assertEqual(Cart.objects.count(), 2)

    def test_anonymous_and_admin_users_cannot_use_customer_carts(self):
        self.client.credentials()
        anonymous = self.client.get("/api/cart/")
        self.assertEqual(anonymous.status_code, 401)

        self.client.credentials(HTTP_AUTHORIZATION=f"Token {self.admin_token.key}")
        admin_response = self.client.get("/api/cart/")
        self.assertEqual(admin_response.status_code, 403)

    def test_add_uses_database_price_merges_rows_and_ignores_client_totals(self):
        payload = {
            "food_id": self.food.pk,
            "quantity": 2,
            "price": "0.01",
            "subtotal": "0.02",
            "total": "0.02",
            "cart_id": 999999,
            "user_id": self.other_customer.pk,
        }
        added = self.client.post("/api/cart/add/", payload, format="json")
        merged = self.client.post(
            "/api/cart/add/",
            {"food_id": self.food.pk, "quantity": 1},
            format="json",
        )

        self.assertEqual(added.status_code, 200)
        self.assertEqual(merged.status_code, 200)
        self.assertEqual(CartItem.objects.filter(cart__user=self.customer).count(), 1)
        item = merged.data["items"][0]
        self.assertEqual(item["food_id"], self.food.pk)
        self.assertEqual(item["unit_price"], "12.50")
        self.assertEqual(item["quantity"], 3)
        self.assertEqual(item["item_subtotal"], "37.50")
        self.assertEqual(merged.data["subtotal"], "37.50")
        self.assertEqual(merged.data["total"], "37.50")
        self.assertEqual(merged.data["total_items"], 3)

    def test_add_rejects_missing_unavailable_and_invalid_values(self):
        unavailable = self.client.post(
            "/api/cart/add/",
            {"food_id": self.unavailable_food.pk, "quantity": 1},
            format="json",
        )
        nonexistent = self.client.post(
            "/api/cart/add/",
            {"food_id": 999999, "quantity": 1},
            format="json",
        )
        zero = self.client.post(
            "/api/cart/add/",
            {"food_id": self.food.pk, "quantity": 0},
            format="json",
        )
        negative = self.client.post(
            "/api/cart/add/",
            {"food_id": self.food.pk, "quantity": -1},
            format="json",
        )
        fractional = self.client.post(
            "/api/cart/add/",
            {"food_id": self.food.pk, "quantity": 1.5},
            format="json",
        )

        self.assertEqual(unavailable.status_code, 400)
        self.assertEqual(nonexistent.status_code, 404)
        self.assertEqual(zero.status_code, 400)
        self.assertEqual(negative.status_code, 400)
        self.assertEqual(fractional.status_code, 400)
        self.assertEqual(CartItem.objects.count(), 0)

    def test_quantity_update_and_current_food_price_recalculate_totals(self):
        added = self.client.post(
            "/api/cart/add/",
            {"food_id": self.food.pk, "quantity": 2},
            format="json",
        )
        cart_item_id = added.data["items"][0]["id"]
        self.food.price = "13.37"
        self.food.save(update_fields=["price"])

        updated = self.client.patch(
            f"/api/cart/items/{cart_item_id}/",
            {"quantity": 3, "price": "1.00", "total": "3.00"},
            format="json",
        )

        self.assertEqual(updated.status_code, 200)
        self.assertEqual(updated.data["items"][0]["unit_price"], "13.37")
        self.assertEqual(updated.data["items"][0]["item_subtotal"], "40.11")
        self.assertEqual(updated.data["subtotal"], "40.11")
        self.assertEqual(updated.data["total"], "40.11")

        for quantity in (0, -1, 1.5):
            invalid = self.client.patch(
                f"/api/cart/items/{cart_item_id}/",
                {"quantity": quantity},
                format="json",
            )
            self.assertEqual(invalid.status_code, 400)

    def test_customer_cannot_read_update_or_remove_another_cart_item(self):
        added = self.client.post(
            "/api/cart/add/",
            {"food_id": self.food.pk, "quantity": 1},
            format="json",
        )
        item_id = added.data["items"][0]["id"]
        self.client.credentials(
            HTTP_AUTHORIZATION=f"Token {self.other_token.key}"
        )

        other_cart = self.client.get("/api/cart/")
        update = self.client.patch(
            f"/api/cart/items/{item_id}/",
            {"quantity": 4},
            format="json",
        )
        remove = self.client.delete(f"/api/cart/items/{item_id}/")

        self.assertEqual(other_cart.status_code, 200)
        self.assertEqual(other_cart.data["items"], [])
        self.assertEqual(update.status_code, 404)
        self.assertEqual(remove.status_code, 404)
        self.assertTrue(CartItem.objects.filter(pk=item_id).exists())

    def test_remove_and_clear_only_change_the_current_customers_cart(self):
        first = self.client.post(
            "/api/cart/add/",
            {"food_id": self.food.pk, "quantity": 2},
            format="json",
        )
        self.client.post(
            "/api/cart/add/",
            {"food_id": self.second_food.pk, "quantity": 1},
            format="json",
        )
        self.client.credentials(
            HTTP_AUTHORIZATION=f"Token {self.other_token.key}"
        )
        other_cart = self.client.post(
            "/api/cart/add/",
            {"food_id": self.food.pk, "quantity": 3},
            format="json",
        )

        self.use_customer()
        item_id = first.data["items"][0]["id"]
        removed = self.client.delete(f"/api/cart/items/{item_id}/")
        cleared = self.client.delete("/api/cart/clear/")

        self.assertEqual(removed.status_code, 200)
        self.assertEqual(removed.data["total"], "7.25")
        self.assertEqual(cleared.status_code, 200)
        self.assertEqual(cleared.data["cart"]["items"], [])
        self.assertEqual(cleared.data["cart"]["subtotal"], "0.00")
        self.assertEqual(cleared.data["cart"]["total"], "0.00")
        self.assertEqual(cleared.data["cart"]["total_items"], 0)
        self.assertEqual(cleared.data["message"], "Cart cleared successfully.")

        self.client.credentials(
            HTTP_AUTHORIZATION=f"Token {self.other_token.key}"
        )
        other_after_clear = self.client.get("/api/cart/")
        self.assertEqual(other_after_clear.data["total_items"], 3)
        self.assertEqual(other_after_clear.data["items"][0]["quantity"], 3)
        self.assertEqual(other_cart.status_code, 200)

    def test_deleted_food_is_removed_from_customer_cart(self):
        self.client.post(
            "/api/cart/add/",
            {"food_id": self.food.pk, "quantity": 1},
            format="json",
        )

        self.food.delete()
        cart = self.client.get("/api/cart/")

        self.assertEqual(cart.status_code, 200)
        self.assertEqual(cart.data["items"], [])
        self.assertEqual(cart.data["subtotal"], "0.00")

class DjangoAdminAdditionalTests(APITestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser(
            email="django-admin@example.com",
            password="A-secure-Password-42!",
        )
        self.client.force_login(self.admin)

    def test_cart_admin_pages_render_computed_prices_and_totals(self):
        media_dir = tempfile.TemporaryDirectory()
        media_settings = override_settings(MEDIA_ROOT=media_dir.name)
        media_settings.enable()
        self.addCleanup(media_settings.disable)
        self.addCleanup(media_dir.cleanup)

        category = Category.objects.create(name="Admin Cart Category")
        food = FoodItem.objects.create(
            name="Admin Cart Dish",
            description="A dish for the cart admin test.",
            image=SimpleUploadedFile(
                "admin-cart-dish.png",
                valid_png(),
                content_type="image/png",
            ),
            category=category,
            price="12.50",
        )
        cart = Cart.objects.create(user=self.admin)
        item = CartItem.objects.create(cart=cart, food=food, quantity=2)
        order = Order.objects.create(
            customer=self.admin,
            subtotal=Decimal("25.00"),
            total_amount=Decimal("25.00"),
        )
        order_item = OrderItem.objects.create(
            order=order,
            food=food,
            food_name=food.name,
            quantity=2,
            unit_price=Decimal("12.50"),
            item_subtotal=Decimal("0.00"),
        )

        cart_list = self.client.get("/admin/accounts/cart/")
        cart_change = self.client.get(f"/admin/accounts/cart/{cart.pk}/change/")
        item_list = self.client.get("/admin/accounts/cartitem/")
        item_change = self.client.get(
            f"/admin/accounts/cartitem/{item.pk}/change/"
        )
        order_list = self.client.get("/admin/accounts/order/")
        order_change = self.client.get(
            f"/admin/accounts/order/{order.pk}/change/"
        )
        order_item_list = self.client.get("/admin/accounts/orderitem/")
        order_item_change = self.client.get(
            f"/admin/accounts/orderitem/{order_item.pk}/change/"
        )

        self.assertEqual(cart_list.status_code, 200)
        self.assertEqual(cart_change.status_code, 200)
        self.assertContains(cart_change, "25.00")
        self.assertEqual(item_list.status_code, 200)
        self.assertEqual(item_change.status_code, 200)
        self.assertContains(item_change, "12.50")
        self.assertContains(item_change, "25.00")
        self.assertEqual(order_list.status_code, 200)
        self.assertEqual(order_change.status_code, 200)
        self.assertContains(order_change, order.order_number)
        self.assertEqual(order_item_list.status_code, 200)
        self.assertEqual(order_item_change.status_code, 200)
        self.assertContains(order_item_change, "12.50")
        self.assertContains(order_item_change, "25.00")

    def test_user_change_form_uses_read_only_password_hash_field(self):
        response = self.client.get(
            f"/admin/accounts/user/{self.admin.pk}/change/"
        )

        self.assertEqual(response.status_code, 200)
        self.assertIsInstance(
            response.context["adminform"].form.fields["password"],
            ReadOnlyPasswordHashField,
        )

    def test_builtin_createsuperuser_uses_email_and_custom_manager(self):
        call_command(
            "createsuperuser",
            email="cli-admin@example.com",
            interactive=False,
            stdout=StringIO(),
            stderr=StringIO(),
        )
        created = User.objects.get(email="cli-admin@example.com")

        self.assertTrue(created.is_superuser)
        self.assertTrue(created.is_staff)
        self.assertEqual(created.role, User.Role.ADMIN)
        self.assertFalse(created.has_usable_password())

    def test_superuser_can_authenticate_to_the_django_admin_with_email(self):
        self.client.logout()

        self.assertTrue(
            self.client.login(
                email="django-admin@example.com",
                password="A-secure-Password-42!",
            )
        )
        self.assertEqual(self.client.get("/admin/").status_code, 200)


class OrderApiTests(APITestCase):
    def setUp(self):
        self.media_dir = tempfile.TemporaryDirectory()
        media_settings = override_settings(MEDIA_ROOT=self.media_dir.name)
        media_settings.enable()
        self.addCleanup(media_settings.disable)
        self.addCleanup(self.media_dir.cleanup)

        self.customer = User.objects.create_user(
            email="orders-customer@example.com",
            password="A-secure-Password-42!",
            first_name="Order",
            last_name="Customer",
            role=User.Role.CUSTOMER,
        )
        self.other_customer = User.objects.create_user(
            email="other-orders@example.com",
            password="A-secure-Password-42!",
            role=User.Role.CUSTOMER,
        )
        self.admin = User.objects.create_superuser(
            email="orders-admin@example.com",
            password="A-secure-Password-42!",
        )
        self.customer_token = Token.objects.create(user=self.customer)
        self.other_token = Token.objects.create(user=self.other_customer)
        self.admin_token = Token.objects.create(user=self.admin)
        self.table = RestaurantTable.objects.create(
            table_number="O-01",
            seating_capacity=2,
        )
        self.other_table = RestaurantTable.objects.create(
            table_number="O-02",
            seating_capacity=4,
        )
        category = Category.objects.create(name="Order Category")
        self.food = self.create_food("Order Burger", category, "250.00", True)
        self.second_food = self.create_food("Order Fries", category, "75.25", True)
        self.use_customer()

    def create_food(self, name, category, price, is_available):
        return FoodItem.objects.create(
            name=name,
            description=f"Description for {name}.",
            image=SimpleUploadedFile(
                f"{name.lower().replace(' ', '-')}.png",
                valid_png(),
                content_type="image/png",
            ),
            category=category,
            price=price,
            is_available=is_available,
        )

    def use_customer(self):
        self.client.credentials(
            HTTP_AUTHORIZATION=f"Token {self.customer_token.key}"
        )

    def add_to_cart(self, user, food, quantity):
        cart, _ = Cart.objects.get_or_create(user=user)
        return CartItem.objects.create(
            cart=cart,
            food=food,
            quantity=quantity,
        )

    def test_customer_places_order_from_cart_with_price_snapshots(self):
        self.add_to_cart(self.customer, self.food, 2)
        self.add_to_cart(self.customer, self.second_food, 1)

        response = self.client.post(
            "/api/orders/",
            {
                "customer_id": self.other_customer.pk,
                "status": Order.Status.COMPLETED,
                "subtotal": "0.01",
                "total_amount": "0.01",
                "items": [{"food_id": self.food.pk, "quantity": 900}],
                "table_id": self.table.pk,
            },
            format="json",
        )

        self.assertEqual(response.status_code, 201)
        order = Order.objects.get(pk=response.data["id"])
        self.assertEqual(order.customer, self.customer)
        self.assertTrue(
            response.data["order_number"].startswith(
                f"ORD-{timezone.now().year}-"
            )
        )
        self.assertEqual(len(response.data["order_number"].rsplit("-", 1)[1]), 32)
        self.assertEqual(order.status, Order.Status.PENDING)
        self.assertEqual(order.table, self.table)
        self.assertEqual(response.data["table_number"], self.table.table_number)
        self.table.refresh_from_db()
        self.assertEqual(self.table.status, RestaurantTable.Status.OCCUPIED)
        self.assertEqual(response.data["customer"]["email"], self.customer.email)
        self.assertEqual(response.data["subtotal"], "575.25")
        self.assertEqual(response.data["total_amount"], "575.25")
        self.assertEqual(response.data["total_items"], 3)
        self.assertEqual(CartItem.objects.filter(cart__user=self.customer).count(), 0)

        burger = next(item for item in response.data["items"] if item["food_name"] == "Order Burger")
        self.assertEqual(burger["quantity"], 2)
        self.assertEqual(burger["unit_price"], "250.00")
        self.assertEqual(burger["item_subtotal"], "500.00")

        self.food.price = Decimal("300.00")
        self.food.save(update_fields=["price"])
        details = self.client.get(f"/api/orders/{order.pk}/")
        stored_burger = next(
            item
            for item in details.data["items"]
            if item["food_name"] == "Order Burger"
        )
        self.assertEqual(stored_burger["unit_price"], "250.00")
        self.assertEqual(stored_burger["item_subtotal"], "500.00")
        self.assertEqual(details.data["total_amount"], "575.25")

    def test_order_placement_requires_a_customer_and_a_nonempty_cart(self):
        self.client.credentials()
        anonymous = self.client.post("/api/orders/", {}, format="json")
        self.assertEqual(anonymous.status_code, 401)

        self.client.credentials(
            HTTP_AUTHORIZATION=f"Token {self.admin_token.key}"
        )
        admin = self.client.post("/api/orders/", {}, format="json")
        self.assertEqual(admin.status_code, 403)

        self.use_customer()
        missing_table = self.client.post("/api/orders/", {}, format="json")
        empty = self.client.post(
            "/api/orders/",
            {"table_id": self.table.pk},
            format="json",
        )
        self.assertEqual(missing_table.status_code, 400)
        self.assertIn("table_id", missing_table.data)
        self.assertEqual(empty.status_code, 400)
        self.assertIn("empty", str(empty.data).lower())
        self.assertEqual(Order.objects.count(), 0)

    def test_unavailable_food_is_reported_without_clearing_cart(self):
        unavailable = self.create_food(
            "Unavailable Noodles",
            self.food.category,
            "100.00",
            False,
        )
        cart_item = self.add_to_cart(self.customer, unavailable, 1)

        response = self.client.post(
            "/api/orders/",
            {"table_id": self.table.pk},
            format="json",
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("Unavailable Noodles", str(response.data))
        self.assertTrue(CartItem.objects.filter(pk=cart_item.pk).exists())
        self.assertEqual(Order.objects.count(), 0)
        self.assertEqual(OrderItem.objects.count(), 0)

    def test_failed_order_item_creation_rolls_back_order_and_preserves_cart(self):
        cart_item = self.add_to_cart(self.customer, self.food, 2)

        with patch.object(OrderItem, "save", side_effect=IntegrityError("test failure")):
            with self.assertRaises(IntegrityError):
                self.client.post(
                    "/api/orders/",
                    {"table_id": self.table.pk},
                    format="json",
                )

        self.assertEqual(Order.objects.count(), 0)
        self.assertEqual(OrderItem.objects.count(), 0)
        self.assertTrue(CartItem.objects.filter(pk=cart_item.pk).exists())
        self.table.refresh_from_db()
        self.assertEqual(self.table.status, RestaurantTable.Status.AVAILABLE)

    def test_customers_only_list_and_retrieve_their_own_orders(self):
        own_item = self.add_to_cart(self.customer, self.food, 1)
        own_order = self.client.post(
            "/api/orders/",
            {"table_id": self.table.pk},
            format="json",
        )
        self.assertEqual(own_order.status_code, 201)

        self.client.credentials(
            HTTP_AUTHORIZATION=f"Token {self.other_token.key}"
        )
        self.add_to_cart(self.other_customer, self.second_food, 2)
        other_order = self.client.post(
            "/api/orders/",
            {"table_id": self.other_table.pk},
            format="json",
        )
        self.assertEqual(other_order.status_code, 201)
        own_list = self.client.get("/api/orders/")
        forbidden_admin_list = self.client.get("/api/admin/orders/")
        forbidden_status = self.client.patch(
            f"/api/admin/orders/{own_order.data['id']}/status/",
            {"status": Order.Status.PREPARING},
            format="json",
        )

        self.assertEqual(own_list.status_code, 200)
        self.assertEqual(own_list.data["count"], 1)
        self.assertEqual(
            own_list.data["results"][0]["id"],
            other_order.data["id"],
        )
        self.assertEqual(forbidden_admin_list.status_code, 403)
        self.assertEqual(forbidden_status.status_code, 403)

        missing_order = self.client.get(f"/api/orders/{own_order.data['id']}/")
        self.assertEqual(missing_order.status_code, 404)
        self.assertTrue(CartItem.objects.filter(pk=own_item.pk).exists() is False)

    def test_admin_can_search_filter_paginate_and_update_order_status(self):
        first = Order.objects.create(
            customer=self.customer,
            subtotal=Decimal("10.00"),
            total_amount=Decimal("10.00"),
        )
        first.status = Order.Status.PREPARING
        first.save(update_fields=["status", "updated_at"])
        Order.objects.create(
            customer=self.other_customer,
            subtotal=Decimal("20.00"),
            total_amount=Decimal("20.00"),
        )
        Order.objects.create(
            customer=self.customer,
            subtotal=Decimal("30.00"),
            total_amount=Decimal("30.00"),
        )

        self.client.credentials(
            HTTP_AUTHORIZATION=f"Token {self.admin_token.key}"
        )
        filtered = self.client.get(
            "/api/admin/orders/",
            {
                "search": self.customer.email,
                "status": Order.Status.PREPARING,
                "date_from": timezone.localdate().isoformat(),
                "date_to": timezone.localdate().isoformat(),
            },
        )
        paginated = self.client.get("/api/admin/orders/?page_size=2")
        detail = self.client.get(f"/api/admin/orders/{first.pk}/")
        updated = self.client.patch(
            f"/api/admin/orders/{first.pk}/status/",
            {"status": Order.Status.READY, "total_amount": "0.01"},
            format="json",
        )
        invalid = self.client.patch(
            f"/api/admin/orders/{first.pk}/status/",
            {"status": "in_transit"},
            format="json",
        )

        self.assertEqual(filtered.status_code, 200)
        self.assertEqual(filtered.data["count"], 1)
        self.assertEqual(filtered.data["results"][0]["id"], first.pk)
        self.assertEqual(filtered.data["stats"]["preparing_orders"], 1)
        self.assertEqual(paginated.data["count"], 3)
        self.assertEqual(len(paginated.data["results"]), 2)
        self.assertIsNotNone(paginated.data["next"])
        self.assertEqual(detail.status_code, 200)
        self.assertEqual(detail.data["customer"]["email"], self.customer.email)
        self.assertEqual(updated.status_code, 200)
        self.assertEqual(updated.data["status"], Order.Status.READY)
        self.assertEqual(updated.data["total_amount"], "10.00")
        self.assertEqual(invalid.status_code, 400)

    def test_order_table_is_claimed_on_placement_and_released_at_terminal_status(self):
        self.add_to_cart(self.customer, self.food, 1)
        created = self.client.post(
            "/api/orders/",
            {"table_id": self.table.pk},
            format="json",
        )
        self.assertEqual(created.status_code, 201)
        order_id = created.data["id"]

        self.table.refresh_from_db()
        self.assertEqual(self.table.status, RestaurantTable.Status.OCCUPIED)
        available = self.client.get("/api/tables/available/")
        self.assertNotIn(self.table.pk, [table["id"] for table in available.data])

        self.add_to_cart(self.other_customer, self.second_food, 1)
        self.client.credentials(
            HTTP_AUTHORIZATION=f"Token {self.other_token.key}"
        )
        already_claimed = self.client.post(
            "/api/orders/",
            {"table_id": self.table.pk},
            format="json",
        )
        self.assertEqual(already_claimed.status_code, 400)
        self.assertTrue(
            CartItem.objects.filter(cart__user=self.other_customer).exists()
        )

        self.client.credentials(
            HTTP_AUTHORIZATION=f"Token {self.admin_token.key}"
        )
        premature_release = self.client.patch(
            f"/api/tables/{self.table.pk}/status/",
            {"status": RestaurantTable.Status.AVAILABLE},
            format="json",
        )
        self.assertEqual(premature_release.status_code, 400)
        self.table.refresh_from_db()
        self.assertEqual(self.table.status, RestaurantTable.Status.OCCUPIED)

        completed = self.client.patch(
            f"/api/admin/orders/{order_id}/status/",
            {"status": Order.Status.COMPLETED},
            format="json",
        )
        self.table.refresh_from_db()
        self.assertEqual(completed.status_code, 200)
        self.assertEqual(self.table.status, RestaurantTable.Status.AVAILABLE)

        reactivated = self.client.patch(
            f"/api/admin/orders/{order_id}/status/",
            {"status": Order.Status.PREPARING},
            format="json",
        )
        self.table.refresh_from_db()
        self.assertEqual(reactivated.status_code, 200)
        self.assertEqual(self.table.status, RestaurantTable.Status.OCCUPIED)

        cancelled = self.client.patch(
            f"/api/admin/orders/{order_id}/status/",
            {"status": Order.Status.CANCELLED},
            format="json",
        )
        self.table.refresh_from_db()
        self.assertEqual(cancelled.status_code, 200)
        self.assertEqual(self.table.status, RestaurantTable.Status.AVAILABLE)

    def test_order_numbers_are_unique_and_food_deletion_keeps_history(self):
        order = Order.objects.create(
            customer=self.customer,
            subtotal=Decimal("0.00"),
            total_amount=Decimal("0.00"),
        )
        another_order = Order.objects.create(
            customer=self.other_customer,
            subtotal=Decimal("0.00"),
            total_amount=Decimal("0.00"),
        )
        self.assertNotEqual(order.order_number, another_order.order_number)

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Order.objects.create(
                    order_number=order.order_number,
                    customer=self.other_customer,
                    subtotal=Decimal("0.00"),
                    total_amount=Decimal("0.00"),
                )

        item = OrderItem.objects.create(
            order=order,
            food=self.food,
            food_name=self.food.name,
            quantity=2,
            unit_price=self.food.price,
            item_subtotal=Decimal("0.00"),
        )
        self.assertEqual(item.item_subtotal, Decimal("500.00"))
        with self.assertRaises(ProtectedError):
            order.delete()

        self.food.delete()
        item.refresh_from_db()
        self.assertIsNone(item.food_id)
        self.assertEqual(item.food_name, "Order Burger")
        self.assertEqual(item.unit_price, Decimal("250.00"))


class AdminDashboardApiTests(APITestCase):
    def setUp(self):
        self.customer = User.objects.create_user(
            email="dashboard-customer@example.com",
            password="A-secure-Password-42!",
            first_name="Dashboard",
            last_name="Customer",
            role=User.Role.CUSTOMER,
        )
        self.admin = User.objects.create_superuser(
            email="dashboard-admin@example.com",
            password="A-secure-Password-42!",
        )
        self.category = Category.objects.create(name="Dashboard Foods")
        self.food = FoodItem.objects.create(
            name="Dashboard Burger",
            description="Dashboard test burger",
            image=SimpleUploadedFile("dashboard-burger.png", valid_png(), content_type="image/png"),
            category=self.category,
            price=Decimal("250.00"),
            is_available=True,
        )
        self.order = Order.objects.create(
            customer=self.customer,
            subtotal=Decimal("250.00"),
            total_amount=Decimal("250.00"),
            status=Order.Status.COMPLETED,
        )
        OrderItem.objects.create(
            order=self.order,
            food=self.food,
            food_name="Dashboard Burger",
            quantity=1,
            unit_price=Decimal("250.00"),
        )
        self.bill = Bill.objects.create(
            order=self.order,
            customer=self.customer,
            subtotal=Decimal("250.00"),
            tax_amount=Decimal("0.00"),
            discount_amount=Decimal("0.00"),
            delivery_charge=Decimal("0.00"),
            total_amount=Decimal("250.00"),
        )
        Payment.objects.create(
            order=self.order,
            bill=self.bill,
            customer=self.customer,
            payment_method=Payment.PaymentMethod.CASH,
            amount=Decimal("250.00"),
            status=Payment.Status.PAID,
            paid_at=timezone.now(),
        )

    def test_dashboard_permissions(self):
        unauthenticated = self.client.get("/api/dashboard/")
        self.assertEqual(unauthenticated.status_code, 401)

        customer_token = Token.objects.create(user=self.customer)
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {customer_token.key}")
        customer = self.client.get("/api/dashboard/")
        self.assertEqual(customer.status_code, 403)

        admin_token = Token.objects.create(user=self.admin)
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {admin_token.key}")
        admin = self.client.get("/api/dashboard/")
        self.assertEqual(admin.status_code, 200)

    def test_dashboard_counts_sales_recent_orders_and_category_distribution(self):
        admin_token = Token.objects.create(user=self.admin)
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {admin_token.key}")
        response = self.client.get("/api/dashboard/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["total_food_items"], 1)
        self.assertEqual(response.data["available_food_items"], 1)
        self.assertEqual(response.data["total_categories"], 1)
        self.assertEqual(response.data["total_customers"], 1)
        self.assertEqual(response.data["total_orders"], 1)
        self.assertEqual(response.data["total_sales"], "250.00")
        self.assertEqual(response.data["paid_payments"], 1)
        self.assertEqual(len(response.data["recent_orders"]), 1)
        self.assertEqual(response.data["recent_orders"][0]["payment_status"], "paid")
        self.assertEqual(response.data["category_distribution"][0]["count"], 1)

    def test_cancelled_and_unpaid_records_do_not_count_as_sales(self):
        cancelled_order = Order.objects.create(
            customer=self.customer,
            subtotal=Decimal("100.00"),
            total_amount=Decimal("100.00"),
            status=Order.Status.CANCELLED,
        )
        cancelled_bill = Bill.objects.create(
            order=cancelled_order,
            customer=self.customer,
            subtotal=Decimal("100.00"),
            total_amount=Decimal("100.00"),
        )
        Payment.objects.create(
            order=cancelled_order,
            bill=cancelled_bill,
            customer=self.customer,
            payment_method=Payment.PaymentMethod.CARD,
            amount=Decimal("100.00"),
            status=Payment.Status.PAID,
            paid_at=timezone.now(),
        )
        unpaid_order = Order.objects.create(
            customer=self.customer,
            subtotal=Decimal("75.00"),
            total_amount=Decimal("75.00"),
        )
        unpaid_bill = Bill.objects.create(
            order=unpaid_order,
            customer=self.customer,
            subtotal=Decimal("75.00"),
            total_amount=Decimal("75.00"),
        )
        Payment.objects.create(
            order=unpaid_order,
            bill=unpaid_bill,
            customer=self.customer,
            payment_method=Payment.PaymentMethod.MOBILE_BANKING,
            amount=Decimal("75.00"),
            status=Payment.Status.PENDING,
        )

        admin_token = Token.objects.create(user=self.admin)
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {admin_token.key}")
        response = self.client.get("/api/dashboard/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["total_sales"], "250.00")
        self.assertEqual(response.data["today_sales"], "250.00")
        self.assertEqual(response.data["pending_payments"], 1)

    def test_report_period_validation_and_sales_report(self):
        admin_token = Token.objects.create(user=self.admin)
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {admin_token.key}")

        invalid = self.client.get("/api/dashboard/reports/?period=year")
        valid = self.client.get("/api/dashboard/reports/?period=7days")

        self.assertEqual(invalid.status_code, 400)
        self.assertEqual(valid.status_code, 200)
        self.assertEqual(valid.data["total_completed_sales"], "250.00")
        self.assertEqual(valid.data["total_paid_orders"], 1)
        self.assertEqual(valid.data["payment_method_breakdown"]["cash"], "250.00")


class AdminCustomerApiTests(APITestCase):
    def setUp(self):
        self.customer = User.objects.create_user(
            email="customer-list@example.com",
            password="A-secure-Password-42!",
            first_name="Alice",
            last_name="Customer",
            phone="+8801700000000",
            role=User.Role.CUSTOMER,
        )
        self.other_customer = User.objects.create_user(
            email="search-target@example.com",
            password="A-secure-Password-42!",
            first_name="Bob",
            last_name="Buyer",
            role=User.Role.CUSTOMER,
        )
        self.admin = User.objects.create_superuser(
            email="customer-admin@example.com",
            password="A-secure-Password-42!",
        )

        paid_order = Order.objects.create(
            customer=self.customer,
            subtotal=Decimal("500.00"),
            total_amount=Decimal("500.00"),
            status=Order.Status.COMPLETED,
        )
        paid_bill = Bill.objects.create(
            order=paid_order,
            customer=self.customer,
            subtotal=Decimal("500.00"),
            tax_amount=Decimal("0.00"),
            discount_amount=Decimal("0.00"),
            delivery_charge=Decimal("0.00"),
            total_amount=Decimal("500.00"),
        )
        Payment.objects.create(
            order=paid_order,
            bill=paid_bill,
            customer=self.customer,
            payment_method=Payment.PaymentMethod.CARD,
            amount=Decimal("500.00"),
            status=Payment.Status.PAID,
            paid_at=timezone.now(),
        )

        cancelled_order = Order.objects.create(
            customer=self.customer,
            subtotal=Decimal("300.00"),
            total_amount=Decimal("300.00"),
            status=Order.Status.CANCELLED,
        )
        cancelled_bill = Bill.objects.create(
            order=cancelled_order,
            customer=self.customer,
            subtotal=Decimal("300.00"),
            tax_amount=Decimal("0.00"),
            discount_amount=Decimal("0.00"),
            delivery_charge=Decimal("0.00"),
            total_amount=Decimal("300.00"),
        )
        Payment.objects.create(
            order=cancelled_order,
            bill=cancelled_bill,
            customer=self.customer,
            payment_method=Payment.PaymentMethod.CASH,
            amount=Decimal("300.00"),
            status=Payment.Status.PAID,
            paid_at=timezone.now(),
        )

    def use_admin(self):
        token = Token.objects.create(user=self.admin)
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {token.key}")

    def test_admin_can_list_and_search_customers(self):
        self.use_admin()
        response = self.client.get("/api/admin/customers/")
        search = self.client.get(
            "/api/admin/customers/",
            {"search": "search-target"},
        )
        full_name_search = self.client.get(
            "/api/admin/customers/",
            {"search": "Alice Customer"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["count"], 2)
        self.assertEqual(search.status_code, 200)
        self.assertEqual(search.data["count"], 1)
        self.assertEqual(search.data["results"][0]["email"], self.other_customer.email)
        self.assertEqual(full_name_search.data["count"], 1)

    def test_customer_forbidden_and_unauthenticated_rejected(self):
        customer_token = Token.objects.create(user=self.customer)
        self.client.credentials(
            HTTP_AUTHORIZATION=f"Token {customer_token.key}"
        )
        forbidden = self.client.get("/api/admin/customers/")
        self.assertEqual(forbidden.status_code, 403)

        self.client.credentials()
        unauthenticated = self.client.get("/api/admin/customers/")
        self.assertEqual(unauthenticated.status_code, 401)

    def test_paid_total_excludes_cancelled_orders_and_password_is_hidden(self):
        self.use_admin()
        response = self.client.get("/api/admin/customers/")
        customer_row = next(
            row
            for row in response.data["results"]
            if row["id"] == self.customer.pk
        )

        self.assertEqual(customer_row["total_orders"], 2)
        self.assertEqual(customer_row["total_paid_amount"], "500.00")
        self.assertEqual(customer_row["full_name"], "Alice Customer")
        serialized = str(response.data)
        self.assertNotIn("password", serialized)
        self.assertNotIn("password_hash", serialized)

    def test_detail_lists_recent_orders_and_admin_can_patch_safe_fields(self):
        self.use_admin()
        detail = self.client.get(
            f"/api/admin/customers/{self.customer.pk}/"
        )
        patched = self.client.patch(
            f"/api/admin/customers/{self.customer.pk}/",
            {
                "full_name": "Alice Updated",
                "phone": " +8801811111111 ",
                "is_active": False,
            },
            format="json",
        )

        self.assertEqual(detail.status_code, 200)
        self.assertEqual(len(detail.data["recent_orders"]), 2)
        self.assertEqual(patched.status_code, 200)
        self.assertEqual(patched.data["full_name"], "Alice Updated")
        self.assertFalse(patched.data["is_active"])
        self.assertEqual(patched.data["phone"], "+8801811111111")

        forbidden_fields = self.client.patch(
            f"/api/admin/customers/{self.customer.pk}/",
            {"role": "admin", "password": "Changed-Password-42!"},
            format="json",
        )
        self.assertEqual(forbidden_fields.status_code, 400)
        self.customer.refresh_from_db()
        self.assertEqual(self.customer.role, User.Role.CUSTOMER)
        self.assertTrue(
            self.customer.check_password("A-secure-Password-42!")
        )
