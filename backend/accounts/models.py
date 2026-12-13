import uuid
from decimal import Decimal, InvalidOperation
from pathlib import Path

from django.core.exceptions import ValidationError
from django.contrib.auth.base_user import BaseUserManager
from django.contrib.auth.models import AbstractUser
from django.db import models, transaction
from django.db.models import Q
from django.db.models.functions import Lower
from django.utils import timezone
from django.core.validators import (
    FileExtensionValidator,
    MaxValueValidator,
    MinValueValidator,
)


MAX_FOOD_IMAGE_SIZE = 5 * 1024 * 1024
MAX_CART_QUANTITY = 2_147_483_647
ACTIVE_ORDER_STATUSES = (
    "pending",
    "confirmed",
    "preparing",
    "ready",
)


def validate_food_image_size(image):
    if image.size > MAX_FOOD_IMAGE_SIZE:
        raise ValidationError("Food images must be 5 MB or smaller.")


def food_image_upload_path(instance, filename):
    extension = Path(filename).suffix.lower()
    return f"food_images/{uuid.uuid4().hex}{extension}"


def generate_order_number():
    return f"ORD-{timezone.now().year}-{uuid.uuid4().hex.upper()}"


class UserManager(BaseUserManager):
    use_in_migrations = True

    def create_user(self, email, password=None, **extra_fields):
        if not email:
            raise ValueError("An email address is required.")
        email = self.normalize_email(email).casefold()
        user = self.model(email=email, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, email, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        extra_fields.setdefault("role", User.Role.ADMIN)
        if extra_fields.get("is_staff") is not True:
            raise ValueError("A superuser must have is_staff=True.")
        if extra_fields.get("is_superuser") is not True:
            raise ValueError("A superuser must have is_superuser=True.")
        return self.create_user(email, password, **extra_fields)


class User(AbstractUser):
    class Role(models.TextChoices):
        ADMIN = "admin", "Admin"
        CUSTOMER = "customer", "Customer"

    username = None
    email = models.EmailField(unique=True)
    role = models.CharField(max_length=20, choices=Role.choices, default=Role.CUSTOMER)
    phone = models.CharField(max_length=30, blank=True, default="")

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = []

    objects = UserManager()

    def __str__(self):
        return self.email


class Category(models.Model):
    name = models.CharField(max_length=100)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]
        verbose_name = "food category"
        verbose_name_plural = "food categories"
        constraints = [
            models.UniqueConstraint(
                Lower("name"),
                name="accounts_category_name_ci_uniq",
            )
        ]

    def clean(self):
        self.name = "" if self.name is None else str(self.name).strip()
        if not self.name:
            raise ValidationError({"name": "Category name cannot be empty."})

        duplicates = type(self).objects.filter(name__iexact=self.name)
        if self.pk:
            duplicates = duplicates.exclude(pk=self.pk)
        if duplicates.exists():
            raise ValidationError({"name": "A category with this name already exists."})

    def __str__(self):
        return self.name


class FoodItem(models.Model):
    name = models.CharField(max_length=150)
    description = models.TextField()
    image = models.ImageField(
        upload_to=food_image_upload_path,
        validators=[
            FileExtensionValidator(allowed_extensions=["jpg", "jpeg", "png", "webp"]),
            validate_food_image_size,
        ],
    )
    category = models.ForeignKey(
        Category,
        on_delete=models.PROTECT,
        related_name="foods",
    )
    price = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))],
    )
    is_available = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]
        constraints = [
            models.CheckConstraint(
                condition=Q(price__gt=0),
                name="accounts_food_price_positive",
            )
        ]

    def clean(self):
        self.name = "" if self.name is None else str(self.name).strip()
        self.description = (
            "" if self.description is None else str(self.description).strip()
        )
        errors = {}
        if not self.name:
            errors["name"] = "Food name cannot be empty."
        if not self.description:
            errors["description"] = "Food description cannot be empty."
        if self.price is not None:
            try:
                price = Decimal(str(self.price))
                if not price.is_finite() or price <= 0:
                    errors["price"] = "Price must be greater than zero."
            except (InvalidOperation, TypeError, ValueError):
                errors["price"] = "Enter a valid price greater than zero."
        if errors:
            raise ValidationError(errors)

    def __str__(self):
        return self.name


class RestaurantTable(models.Model):
    class Status(models.TextChoices):
        AVAILABLE = "available", "Available"
        RESERVED = "reserved", "Reserved"
        OCCUPIED = "occupied", "Occupied"

    table_number = models.CharField(max_length=20)
    seating_capacity = models.PositiveIntegerField(
        validators=[MinValueValidator(1)]
    )
    status = models.CharField(
        max_length=10,
        choices=Status.choices,
        default=Status.AVAILABLE,
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["table_number"]
        constraints = [
            models.UniqueConstraint(
                Lower("table_number"),
                name="accounts_table_number_ci_uniq",
            ),
            models.CheckConstraint(
                condition=Q(seating_capacity__gt=0),
                name="accounts_table_capacity_positive",
            ),
            models.CheckConstraint(
                condition=Q(status__in=["available", "reserved", "occupied"]),
                name="accounts_table_status_valid",
            ),
        ]

    def clean(self):
        self.table_number = (
            "" if self.table_number is None else str(self.table_number).strip()
        )
        errors = {}
        if not self.table_number:
            errors["table_number"] = "Table number cannot be empty."
        if (
            self.pk
            and self.status == self.Status.AVAILABLE
            and Order.objects.filter(
                table_id=self.pk,
                status__in=ACTIVE_ORDER_STATUSES,
            ).exists()
        ):
            errors["status"] = "A table with an active order cannot be made available."
        if errors:
            raise ValidationError(errors)

    def __str__(self):
        return f"Table {self.table_number}"


class Cart(models.Model):
    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name="cart",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["id"]

    @property
    def subtotal(self):
        return sum(
            (item.item_subtotal for item in self.items.all()),
            Decimal("0.00"),
        )

    @property
    def total(self):
        return self.subtotal

    @property
    def total_items(self):
        return sum(item.quantity for item in self.items.all())

    def __str__(self):
        return f"Cart for {self.user.email}"


class CartItem(models.Model):
    cart = models.ForeignKey(
        Cart,
        on_delete=models.CASCADE,
        related_name="items",
    )
    food = models.ForeignKey(
        FoodItem,
        on_delete=models.CASCADE,
        related_name="cart_items",
    )
    quantity = models.PositiveIntegerField(
        validators=[
            MinValueValidator(1),
            MaxValueValidator(MAX_CART_QUANTITY),
        ],
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["id"]
        constraints = [
            models.UniqueConstraint(
                fields=("cart", "food"),
                name="accounts_cartitem_cart_food_uniq",
            ),
            models.CheckConstraint(
                condition=Q(quantity__gt=0)
                & Q(quantity__lte=MAX_CART_QUANTITY),
                name="accounts_cartitem_quantity_valid",
            ),
        ]

    @property
    def unit_price(self):
        return self.food.price

    @property
    def item_subtotal(self):
        return self.unit_price * self.quantity

    def __str__(self):
        return f"{self.food.name} x {self.quantity}"


class Order(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        CONFIRMED = "confirmed", "Confirmed"
        PREPARING = "preparing", "Preparing"
        READY = "ready", "Ready"
        COMPLETED = "completed", "Completed"
        CANCELLED = "cancelled", "Cancelled"

    order_number = models.CharField(
        max_length=48,
        unique=True,
        default=generate_order_number,
        editable=False,
    )
    customer = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        related_name="orders",
    )
    table = models.ForeignKey(
        RestaurantTable,
        on_delete=models.PROTECT,
        related_name="orders",
        null=True,
        blank=True,
    )
    subtotal = models.DecimalField(
        max_digits=22,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.00"))],
    )
    total_amount = models.DecimalField(
        max_digits=22,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.00"))],
    )
    status = models.CharField(
        max_length=10,
        choices=Status.choices,
        default=Status.PENDING,
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        constraints = [
            models.UniqueConstraint(
                fields=("table",),
                condition=Q(
                    table__isnull=False,
                    status__in=ACTIVE_ORDER_STATUSES,
                ),
                name="accounts_one_active_order_per_table",
            ),
            models.CheckConstraint(
                condition=Q(subtotal__gte=0),
                name="accounts_order_subtotal_nonneg",
            ),
            models.CheckConstraint(
                condition=Q(total_amount__gte=0),
                name="accounts_order_total_nonneg",
            ),
            models.CheckConstraint(
                condition=Q(
                    status__in=[
                        "pending",
                        "confirmed",
                        "preparing",
                        "ready",
                        "completed",
                        "cancelled",
                    ]
                ),
                name="accounts_order_status_valid",
            ),
        ]

    def __str__(self):
        return self.order_number

    def clean(self):
        if not self.table_id or self.status not in ACTIVE_ORDER_STATUSES:
            return

        errors = {}
        table = RestaurantTable.objects.filter(pk=self.table_id).first()
        if table is None:
            errors["table"] = "Select a valid restaurant table."
        else:
            previous = None
            if self.pk:
                previous = (
                    type(self).objects.filter(pk=self.pk)
                    .values("table_id", "status")
                    .first()
                )
            already_active_at_table = bool(
                previous
                and previous["table_id"] == self.table_id
                and previous["status"] in ACTIVE_ORDER_STATUSES
            )
            active_order_exists = (
                type(self).objects.filter(
                    table_id=self.table_id,
                    status__in=ACTIVE_ORDER_STATUSES,
                )
                .exclude(pk=self.pk)
                .exists()
            )
            if active_order_exists:
                errors["table"] = "This table already has an active order."
            elif not already_active_at_table and table.status != RestaurantTable.Status.AVAILABLE:
                errors["table"] = "Only available tables can be assigned to an order."

        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        using = kwargs.get("using") or self._state.db or "default"
        with transaction.atomic(using=using):
            previous = None
            if not self._state.adding:
                previous = (
                    type(self).objects.using(using)
                    .select_for_update()
                    .filter(pk=self.pk)
                    .values("table_id", "status")
                    .first()
                )

            old_table_id = previous["table_id"] if previous else None
            old_is_active = bool(
                previous and previous["status"] in ACTIVE_ORDER_STATUSES
            )
            new_is_active = bool(
                self.table_id and self.status in ACTIVE_ORDER_STATUSES
            )
            table_ids = {
                table_id
                for table_id in (old_table_id, self.table_id if new_is_active else None)
                if table_id is not None
            }
            tables = {
                table.pk: table
                for table in RestaurantTable.objects.using(using)
                .select_for_update()
                .filter(pk__in=table_ids)
                .order_by("pk")
            }

            same_active_table = (
                old_is_active and old_table_id == self.table_id and new_is_active
            )
            if new_is_active:
                table = tables.get(self.table_id)
                if table is None:
                    raise ValidationError({"table": "Select a valid restaurant table."})
                other_active_order_exists = (
                    type(self).objects.using(using)
                    .filter(
                        table_id=self.table_id,
                        status__in=ACTIVE_ORDER_STATUSES,
                    )
                    .exclude(pk=self.pk)
                    .exists()
                )
                if other_active_order_exists:
                    raise ValidationError(
                        {"table": "This table already has an active order."}
                    )
                if not same_active_table and table.status != RestaurantTable.Status.AVAILABLE:
                    raise ValidationError(
                        {"table": "Only available tables can be assigned to an order."}
                    )
                if table.status != RestaurantTable.Status.OCCUPIED:
                    table.status = RestaurantTable.Status.OCCUPIED
                    table.save(update_fields=["status", "updated_at"])

            result = super().save(*args, **kwargs)

            should_release_old_table = old_is_active and (
                not new_is_active or old_table_id != self.table_id
            )
            if should_release_old_table:
                old_table = tables.get(old_table_id)
                other_active_order_exists = (
                    type(self).objects.using(using)
                    .filter(
                        table_id=old_table_id,
                        status__in=ACTIVE_ORDER_STATUSES,
                    )
                    .exclude(pk=self.pk)
                    .exists()
                )
                if (
                    old_table
                    and not other_active_order_exists
                    and old_table.status != RestaurantTable.Status.AVAILABLE
                ):
                    old_table.status = RestaurantTable.Status.AVAILABLE
                    old_table.save(update_fields=["status", "updated_at"])

        return result


class OrderItem(models.Model):
    order = models.ForeignKey(
        Order,
        on_delete=models.PROTECT,
        related_name="items",
    )
    food = models.ForeignKey(
        FoodItem,
        on_delete=models.SET_NULL,
        related_name="order_items",
        null=True,
        blank=True,
    )
    food_name = models.CharField(max_length=150)
    quantity = models.PositiveIntegerField(
        validators=[
            MinValueValidator(1),
            MaxValueValidator(MAX_CART_QUANTITY),
        ],
    )
    unit_price = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.00"))],
    )
    item_subtotal = models.DecimalField(
        max_digits=20,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.00"))],
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["id"]
        constraints = [
            models.CheckConstraint(
                condition=Q(quantity__gt=0)
                & Q(quantity__lte=MAX_CART_QUANTITY),
                name="accounts_orderitem_quantity_valid",
            ),
            models.CheckConstraint(
                condition=Q(unit_price__gte=0),
                name="accounts_orderitem_price_nonneg",
            ),
            models.CheckConstraint(
                condition=Q(item_subtotal__gte=0),
                name="accounts_orderitem_subtotal_nonneg",
            ),
        ]

    def save(self, *args, **kwargs):
        if self.food_id and not self.food_name:
            self.food_name = self.food.name
        self.unit_price = Decimal(str(self.unit_price))
        self.item_subtotal = self.unit_price * self.quantity
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.food_name} x {self.quantity}"


def generate_bill_number():
    return f"BILL-{timezone.now().year}-{uuid.uuid4().hex[:12].upper()}"


def generate_payment_reference():
    return f"PAY-{timezone.now().year}-{uuid.uuid4().hex[:12].upper()}"


class Bill(models.Model):
    bill_number = models.CharField(
        max_length=48,
        unique=True,
        default=generate_bill_number,
        editable=False,
    )
    order = models.OneToOneField(
        Order,
        on_delete=models.PROTECT,
        related_name="bill",
    )
    customer = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        related_name="bills",
    )
    subtotal = models.DecimalField(max_digits=10, decimal_places=2)
    tax_amount = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=Decimal("0.00"),
    )
    discount_amount = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=Decimal("0.00"),
    )
    delivery_charge = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=Decimal("0.00"),
    )
    total_amount = models.DecimalField(max_digits=10, decimal_places=2)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        constraints = [
            models.CheckConstraint(
                condition=Q(subtotal__gte=0),
                name="accounts_bill_subtotal_nonneg",
            ),
            models.CheckConstraint(
                condition=Q(tax_amount__gte=0),
                name="accounts_bill_tax_nonneg",
            ),
            models.CheckConstraint(
                condition=Q(discount_amount__gte=0),
                name="accounts_bill_discount_nonneg",
            ),
            models.CheckConstraint(
                condition=Q(delivery_charge__gte=0),
                name="accounts_bill_delivery_nonneg",
            ),
            models.CheckConstraint(
                condition=Q(total_amount__gte=0),
                name="accounts_bill_total_nonneg",
            ),
        ]

    def __str__(self):
        return self.bill_number


class Payment(models.Model):
    class PaymentMethod(models.TextChoices):
        CASH = "cash", "Cash"
        CARD = "card", "Card"
        MOBILE_BANKING = "mobile_banking", "Mobile Banking"

    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        PAID = "paid", "Paid"

    payment_reference = models.CharField(
        max_length=48,
        unique=True,
        default=generate_payment_reference,
        editable=False,
    )
    order = models.ForeignKey(
        Order,
        on_delete=models.PROTECT,
        related_name="payments",
    )
    bill = models.ForeignKey(
        Bill,
        on_delete=models.PROTECT,
        related_name="payments",
    )
    customer = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        related_name="payments",
    )
    payment_method = models.CharField(
        max_length=20,
        choices=PaymentMethod.choices,
    )
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    status = models.CharField(
        max_length=10,
        choices=Status.choices,
        default=Status.PENDING,
    )
    transaction_id = models.CharField(max_length=64, blank=True, default="")
    paid_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        constraints = [
            models.CheckConstraint(
                condition=Q(amount__gte=0),
                name="accounts_payment_amount_nonneg",
            ),
            models.UniqueConstraint(
                fields=["bill"],
                condition=Q(status="paid"),
                name="accounts_one_paid_payment_per_bill",
            ),
        ]

    def __str__(self):
        return self.payment_reference
