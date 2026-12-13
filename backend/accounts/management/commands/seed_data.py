import os
from decimal import Decimal
from pathlib import Path

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.files import File
from django.core.management.base import BaseCommand, CommandError
from django.core.validators import validate_email
from django.db import IntegrityError, transaction

from accounts.models import Category, FoodItem, RestaurantTable


User = get_user_model()

SAMPLE_CATEGORIES = (
    "Fast Food",
    "Pizza",
    "Burger",
    "Drinks",
    "Desserts",
    "Rice and Meals",
)

SAMPLE_TABLES = (
    ("Table 1", 2, RestaurantTable.Status.AVAILABLE),
    ("Table 2", 4, RestaurantTable.Status.AVAILABLE),
    ("Table 3", 4, RestaurantTable.Status.RESERVED),
    ("Table 4", 6, RestaurantTable.Status.OCCUPIED),
    ("Table 5", 2, RestaurantTable.Status.AVAILABLE),
)

SAMPLE_FOODS = (
    {
        "name": "Chicken Burger",
        "description": "Grilled chicken with crisp lettuce in a toasted bun.",
        "category": "Burger",
        "price": Decimal("11.50"),
        "image_stem": "chicken-burger",
    },
    {
        "name": "Beef Burger",
        "description": "Seasoned beef patty with tomato and house sauce.",
        "category": "Burger",
        "price": Decimal("12.50"),
        "image_stem": "beef-burger",
    },
    {
        "name": "Margherita Pizza",
        "description": "Tomato, mozzarella, basil and olive oil on a crisp crust.",
        "category": "Pizza",
        "price": Decimal("13.00"),
        "image_stem": "margherita-pizza",
    },
    {
        "name": "Chicken Pizza",
        "description": "Roasted chicken, mozzarella and vegetables on tomato sauce.",
        "category": "Pizza",
        "price": Decimal("15.00"),
        "image_stem": "chicken-pizza",
    },
    {
        "name": "French Fries",
        "description": "Golden fries served with a light seasoning.",
        "category": "Fast Food",
        "price": Decimal("5.00"),
        "image_stem": "french-fries",
    },
    {
        "name": "Chicken Biryani",
        "description": "Fragrant rice with spiced chicken and warm aromatics.",
        "category": "Rice and Meals",
        "price": Decimal("15.00"),
        "image_stem": "chicken-biryani",
    },
    {
        "name": "Fresh Orange Juice",
        "description": "Freshly squeezed orange juice served chilled.",
        "category": "Drinks",
        "price": Decimal("4.50"),
        "image_stem": "fresh-orange-juice",
    },
    {
        "name": "Chocolate Cake",
        "description": "Rich chocolate cake with smooth chocolate frosting.",
        "category": "Desserts",
        "price": Decimal("7.00"),
        "image_stem": "chocolate-cake",
    },
)

IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}


class Command(BaseCommand):
    help = "Create missing demo categories, tables, and a development customer."

    def add_arguments(self, parser):
        parser.add_argument(
            "--food-images-dir",
            type=Path,
            help=(
                "Optional directory containing the eight sample food images "
                "named by their sample image stems."
            ),
        )

    def handle(self, *args, **options):
        email = os.environ.get(
            "SEED_CUSTOMER_EMAIL",
            "testcustomer@example.com",
        ).strip()
        if not email:
            raise CommandError("SEED_CUSTOMER_EMAIL cannot be empty.")
        try:
            validate_email(email)
        except ValidationError as exc:
            raise CommandError("SEED_CUSTOMER_EMAIL must be a valid email.") from exc
        email = User.objects.normalize_email(email).casefold()

        image_paths = self.resolve_food_images(options["food_images_dir"])

        created_categories = 0
        created_tables = 0
        with transaction.atomic():
            for name in SAMPLE_CATEGORIES:
                _, created = Category.objects.get_or_create(
                    name__iexact=name,
                    defaults={"name": name},
                )
                created_categories += created

            for table_number, capacity, status in SAMPLE_TABLES:
                _, created = RestaurantTable.objects.get_or_create(
                    table_number__iexact=table_number,
                    defaults={
                        "table_number": table_number,
                        "seating_capacity": capacity,
                        "status": status,
                    },
                )
                created_tables += created

            customer_created = self.create_customer(email)

        existing_categories = len(SAMPLE_CATEGORIES) - created_categories
        existing_tables = len(SAMPLE_TABLES) - created_tables
        self.stdout.write(
            self.style.SUCCESS(
                f"Categories: {created_categories} created, "
                f"{existing_categories} already existed."
            )
        )
        self.stdout.write(
            self.style.SUCCESS(
                f"Tables: {created_tables} created, "
                f"{existing_tables} already existed."
            )
        )
        self.stdout.write(
            self.style.SUCCESS(
                "Development customer "
                + ("created." if customer_created else "already exists; left unchanged.")
            )
        )

        if image_paths is None:
            existing_foods = sum(
                FoodItem.objects.filter(name__iexact=item["name"]).exists()
                for item in SAMPLE_FOODS
            )
            skipped_foods = len(SAMPLE_FOODS) - existing_foods
            self.stdout.write(
                "Food items: "
                f"{existing_foods} already existed; {skipped_foods} skipped because "
                "FoodItem.image is required. Pass --food-images-dir with valid local "
                "images to seed the remaining foods."
            )
        else:
            created_foods, existing_foods = self.create_foods(image_paths)
            self.stdout.write(
                self.style.SUCCESS(
                    f"Food items: {created_foods} created, "
                    f"{existing_foods} already existed."
                )
            )

        password = os.environ.get("SEED_CUSTOMER_PASSWORD")
        if customer_created and not password:
            self.stdout.write(
                "The development customer has no usable password. Set "
                "SEED_CUSTOMER_PASSWORD before running this command to create "
                "a password-enabled customer."
            )

    def create_customer(self, email):
        if User.objects.filter(email__iexact=email).exists():
            return False

        password = os.environ.get("SEED_CUSTOMER_PASSWORD") or None
        try:
            with transaction.atomic():
                User.objects.create_user(
                    email=email,
                    password=password,
                    first_name="Test",
                    last_name="Customer",
                    role=User.Role.CUSTOMER,
                    is_staff=False,
                    is_superuser=False,
                )
        except IntegrityError:
            if User.objects.filter(email__iexact=email).exists():
                return False
            raise
        return True

    def resolve_food_images(self, directory):
        if directory is None:
            return None

        directory = directory.expanduser()
        if not directory.is_dir():
            raise CommandError(f"Food image directory does not exist: {directory}")

        image_by_stem = {}
        for path in sorted(directory.iterdir()):
            if path.is_file() and path.suffix.casefold() in IMAGE_EXTENSIONS:
                image_by_stem.setdefault(path.stem.casefold(), path)

        resolved = {}
        missing = []
        for item in SAMPLE_FOODS:
            if FoodItem.objects.filter(name__iexact=item["name"]).exists():
                continue
            image_path = image_by_stem.get(item["image_stem"])
            if image_path is None:
                missing.append(item["image_stem"])
            else:
                resolved[item["name"]] = image_path

        if missing:
            raise CommandError(
                "Missing local food images for: "
                + ", ".join(missing)
                + ". Expected supported .jpg, .jpeg, .png, or .webp files "
                "named with the corresponding sample image stem."
            )
        return resolved

    def create_foods(self, image_paths):
        categories = {}
        for category_name in SAMPLE_CATEGORIES:
            category = Category.objects.filter(name__iexact=category_name).first()
            if category is None:
                raise CommandError(
                    f"Required sample category is missing: {category_name}."
                )
            categories[category_name.casefold()] = category

        created = 0
        existing = 0
        for item in SAMPLE_FOODS:
            if FoodItem.objects.filter(name__iexact=item["name"]).exists():
                existing += 1
                continue

            image_path = image_paths[item["name"]]
            try:
                with image_path.open("rb") as image_file:
                    food = FoodItem(
                        name=item["name"],
                        description=item["description"],
                        category=categories[item["category"].casefold()],
                        price=item["price"],
                        is_available=True,
                    )
                    food.image = File(image_file, name=image_path.name)
                    food.full_clean()
                    with transaction.atomic():
                        food.save()
            except ValidationError as exc:
                raise CommandError(
                    f"Invalid sample image for {item['name']}: {exc}"
                ) from exc
            except OSError as exc:
                raise CommandError(
                    f"Could not read sample image: {image_path}"
                ) from exc
            created += 1

        return created, existing
