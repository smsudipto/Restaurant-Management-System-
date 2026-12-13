from django.contrib.auth import authenticate, get_user_model, password_validation
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import IntegrityError, transaction
from rest_framework import serializers
from rest_framework.exceptions import AuthenticationFailed

from .models import (
    Bill,
    MAX_CART_QUANTITY,
    Cart,
    CartItem,
    Category,
    FoodItem,
    Order,
    OrderItem,
    Payment,
    RestaurantTable,
    ACTIVE_ORDER_STATUSES,
)


User = get_user_model()


class CategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = Category
        fields = ("id", "name", "created_at", "updated_at")
        read_only_fields = ("id", "created_at", "updated_at")

    def validate_name(self, value):
        category = self.instance or Category()
        category.name = value.strip()
        try:
            category.full_clean()
        except DjangoValidationError as exc:
            errors = getattr(exc, "message_dict", {"name": exc.messages})
            raise serializers.ValidationError(errors.get("name", exc.messages)) from exc
        return category.name

    def create(self, validated_data):
        try:
            with transaction.atomic():
                return super().create(validated_data)
        except IntegrityError as exc:
            raise serializers.ValidationError(
                {"name": "A category with this name already exists."}
            ) from exc

    def update(self, instance, validated_data):
        try:
            with transaction.atomic():
                return super().update(instance, validated_data)
        except IntegrityError as exc:
            raise serializers.ValidationError(
                {"name": "A category with this name already exists."}
            ) from exc


class FoodItemSerializer(serializers.ModelSerializer):
    category_name = serializers.CharField(source="category.name", read_only=True)

    class Meta:
        model = FoodItem
        fields = (
            "id",
            "name",
            "description",
            "image",
            "category",
            "category_name",
            "price",
            "is_available",
            "created_at",
            "updated_at",
        )
        read_only_fields = ("id", "category_name", "created_at", "updated_at")

    def validate_name(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("Food name cannot be empty.")
        return value

    def validate_description(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("Food description cannot be empty.")
        return value

    def validate_price(self, value):
        if value <= 0:
            raise serializers.ValidationError("Price must be greater than zero.")
        return value


class FoodAvailabilitySerializer(serializers.Serializer):
    is_available = serializers.BooleanField()


class RestaurantTableSerializer(serializers.ModelSerializer):
    class Meta:
        model = RestaurantTable
        fields = (
            "id",
            "table_number",
            "seating_capacity",
            "status",
            "created_at",
            "updated_at",
        )
        read_only_fields = ("id", "created_at", "updated_at")

    def validate_table_number(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("Table number cannot be empty.")
        duplicates = RestaurantTable.objects.filter(table_number__iexact=value)
        if self.instance:
            duplicates = duplicates.exclude(pk=self.instance.pk)
        if duplicates.exists():
            raise serializers.ValidationError("This table number is already in use.")
        return value

    def validate_status(self, value):
        if (
            value == RestaurantTable.Status.AVAILABLE
            and self.instance
            and Order.objects.filter(
                table=self.instance,
                status__in=ACTIVE_ORDER_STATUSES,
            ).exists()
        ):
            raise serializers.ValidationError(
                "A table with an active order cannot be made available."
            )
        return value

    def create(self, validated_data):
        try:
            with transaction.atomic():
                return super().create(validated_data)
        except IntegrityError as exc:
            raise serializers.ValidationError(
                {"table_number": "This table number is already in use."}
            ) from exc

    def update(self, instance, validated_data):
        try:
            with transaction.atomic():
                return super().update(instance, validated_data)
        except IntegrityError as exc:
            raise serializers.ValidationError(
                {"table_number": "This table number is already in use."}
            ) from exc


class TableStatusSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=RestaurantTable.Status.choices)

    def validate_status(self, value):
        table = self.context.get("table")
        if (
            value == RestaurantTable.Status.AVAILABLE
            and table
            and Order.objects.filter(
                table=table,
                status__in=ACTIVE_ORDER_STATUSES,
            ).exists()
        ):
            raise serializers.ValidationError(
                "A table with an active order cannot be made available."
            )
        return value


class PlaceOrderSerializer(serializers.Serializer):
    table_id = serializers.IntegerField(min_value=1)


class StrictPositiveIntegerField(serializers.IntegerField):
    def to_internal_value(self, data):
        if isinstance(data, (bool, float)):
            self.fail("invalid")
        return super().to_internal_value(data)


class CartAddSerializer(serializers.Serializer):
    food_id = StrictPositiveIntegerField(min_value=1)
    quantity = StrictPositiveIntegerField(min_value=1, max_value=MAX_CART_QUANTITY)


class CartQuantitySerializer(serializers.Serializer):
    quantity = StrictPositiveIntegerField(min_value=1, max_value=MAX_CART_QUANTITY)


class CartItemSerializer(serializers.ModelSerializer):
    food_id = serializers.IntegerField(read_only=True)
    food_name = serializers.CharField(source="food.name", read_only=True)
    food_image = serializers.SerializerMethodField()
    unit_price = serializers.DecimalField(
        source="food.price",
        max_digits=10,
        decimal_places=2,
        read_only=True,
    )
    item_subtotal = serializers.DecimalField(
        max_digits=22,
        decimal_places=2,
        read_only=True,
    )
    is_available = serializers.BooleanField(
        source="food.is_available",
        read_only=True,
    )

    class Meta:
        model = CartItem
        fields = (
            "id",
            "food_id",
            "food_name",
            "food_image",
            "unit_price",
            "quantity",
            "item_subtotal",
            "is_available",
        )
        read_only_fields = fields

    def get_food_image(self, item):
        if not item.food.image:
            return None
        try:
            image_url = item.food.image.url
        except ValueError:
            return None
        request = self.context.get("request")
        return request.build_absolute_uri(image_url) if request else image_url


class CartSerializer(serializers.ModelSerializer):
    items = CartItemSerializer(many=True, read_only=True)
    subtotal = serializers.DecimalField(
        max_digits=22,
        decimal_places=2,
        read_only=True,
    )
    total = serializers.DecimalField(
        max_digits=22,
        decimal_places=2,
        read_only=True,
    )
    total_items = serializers.IntegerField(read_only=True)

    class Meta:
        model = Cart
        fields = ("id", "items", "subtotal", "total", "total_items")
        read_only_fields = fields


class OrderCustomerSerializer(serializers.ModelSerializer):
    full_name = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = ("id", "email", "full_name")

    def get_full_name(self, user):
        return user.get_full_name().strip() or user.email


class OrderItemSerializer(serializers.ModelSerializer):
    food_id = serializers.IntegerField(read_only=True, allow_null=True)
    food_image = serializers.SerializerMethodField()

    class Meta:
        model = OrderItem
        fields = (
            "id",
            "food_id",
            "food_name",
            "food_image",
            "quantity",
            "unit_price",
            "item_subtotal",
        )
        read_only_fields = fields

    def get_food_image(self, item):
        if not item.food or not item.food.image:
            return None
        try:
            image_url = item.food.image.url
        except ValueError:
            return None
        request = self.context.get("request")
        return request.build_absolute_uri(image_url) if request else image_url


class OrderListSerializer(serializers.ModelSerializer):
    customer = OrderCustomerSerializer(read_only=True)
    table_number = serializers.CharField(
        source="table.table_number",
        read_only=True,
        allow_null=True,
    )
    total_items = serializers.SerializerMethodField()

    class Meta:
        model = Order
        fields = (
            "id",
            "order_number",
            "customer",
            "table_number",
            "created_at",
            "total_amount",
            "status",
            "total_items",
        )
        read_only_fields = fields

    def get_total_items(self, order):
        return sum(item.quantity for item in order.items.all())


class OrderSerializer(serializers.ModelSerializer):
    customer = OrderCustomerSerializer(read_only=True)
    table_number = serializers.CharField(
        source="table.table_number",
        read_only=True,
        allow_null=True,
    )
    items = OrderItemSerializer(many=True, read_only=True)
    total_items = serializers.SerializerMethodField()

    class Meta:
        model = Order
        fields = (
            "id",
            "order_number",
            "customer",
            "table_number",
            "items",
            "subtotal",
            "total_amount",
            "total_items",
            "status",
            "created_at",
            "updated_at",
        )
        read_only_fields = fields

    def get_total_items(self, order):
        return sum(item.quantity for item in order.items.all())


class OrderStatusUpdateSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=Order.Status.choices)


class BillItemSerializer(serializers.ModelSerializer):
    food_id = serializers.IntegerField(read_only=True, allow_null=True)
    food_image = serializers.SerializerMethodField()
    item_subtotal = serializers.DecimalField(
        max_digits=20,
        decimal_places=2,
        read_only=True,
    )

    class Meta:
        model = OrderItem
        fields = (
            "id",
            "food_id",
            "food_name",
            "food_image",
            "quantity",
            "unit_price",
            "item_subtotal",
        )
        read_only_fields = fields

    def get_food_image(self, item):
        if not item.food or not item.food.image:
            return None
        try:
            image_url = item.food.image.url
        except ValueError:
            return None
        request = self.context.get("request")
        return request.build_absolute_uri(image_url) if request else image_url


class BillSerializer(serializers.ModelSerializer):
    order_number = serializers.CharField(source="order.order_number", read_only=True)
    customer = OrderCustomerSerializer(read_only=True)
    items = serializers.SerializerMethodField()
    is_payable = serializers.SerializerMethodField()

    class Meta:
        model = Bill
        fields = (
            "id",
            "bill_number",
            "order",
            "order_number",
            "customer",
            "items",
            "subtotal",
            "tax_amount",
            "discount_amount",
            "delivery_charge",
            "total_amount",
            "is_payable",
            "created_at",
            "updated_at",
        )
        read_only_fields = fields

    def get_items(self, bill):
        items = bill.order.items.select_related("food").all()
        return BillItemSerializer(
            items,
            many=True,
            context=self.context,
        ).data

    def get_is_payable(self, bill):
        if bill.order.status == Order.Status.CANCELLED:
            return False
        return not bill.payments.filter(status=Payment.Status.PAID).exists()


class PaymentCreateSerializer(serializers.Serializer):
    bill_id = serializers.IntegerField(required=False, min_value=1)
    order_id = serializers.IntegerField(required=False, min_value=1)
    payment_method = serializers.ChoiceField(
        choices=Payment.PaymentMethod.choices,
    )

    def validate(self, attrs):
        for forbidden in ("amount", "status", "customer_id", "customer"):
            if forbidden in self.initial_data:
                raise serializers.ValidationError(
                    {forbidden: "This field is controlled by the server and cannot be submitted."}
                )
        if "bill_id" not in attrs and "order_id" not in attrs:
            raise serializers.ValidationError(
                {"bill_id": "Provide a bill_id or order_id."}
            )
        return attrs


class PaymentHistorySerializer(serializers.ModelSerializer):
    order_number = serializers.CharField(source="order.order_number", read_only=True)
    bill_number = serializers.CharField(source="bill.bill_number", read_only=True)
    customer = OrderCustomerSerializer(read_only=True)
    payment_method_label = serializers.CharField(
        source="get_payment_method_display",
        read_only=True,
    )
    status_label = serializers.CharField(
        source="get_status_display",
        read_only=True,
    )

    class Meta:
        model = Payment
        fields = (
            "id",
            "payment_reference",
            "order",
            "order_number",
            "bill",
            "bill_number",
            "customer",
            "payment_method",
            "payment_method_label",
            "amount",
            "status",
            "status_label",
            "transaction_id",
            "paid_at",
            "created_at",
            "updated_at",
        )
        read_only_fields = fields


class AdminCustomerListSerializer(serializers.ModelSerializer):
    full_name = serializers.SerializerMethodField()
    total_orders = serializers.IntegerField(read_only=True)
    total_paid_amount = serializers.DecimalField(
        max_digits=22,
        decimal_places=2,
        read_only=True,
    )

    class Meta:
        model = User
        fields = (
            "id",
            "full_name",
            "email",
            "phone",
            "date_joined",
            "is_active",
            "total_orders",
            "total_paid_amount",
        )
        read_only_fields = (
            "id",
            "email",
            "date_joined",
            "total_orders",
            "total_paid_amount",
        )

    def get_full_name(self, user):
        return user.get_full_name().strip() or user.email


class AdminCustomerUpdateSerializer(serializers.ModelSerializer):
    full_name = serializers.CharField(
        max_length=150,
        required=False,
        allow_blank=True,
    )

    class Meta:
        model = User
        fields = ("full_name", "phone", "is_active")

    def validate_phone(self, value):
        return value.strip()

    def validate_full_name(self, value):
        return value.strip()

    def update(self, instance, validated_data):
        full_name = validated_data.pop("full_name", None)
        if full_name is not None:
            name_parts = full_name.split(maxsplit=1)
            instance.first_name = name_parts[0] if name_parts else ""
            instance.last_name = name_parts[1] if len(name_parts) > 1 else ""
        return super().update(instance, validated_data)


class AdminCustomerRecentOrderSerializer(serializers.ModelSerializer):
    class Meta:
        model = Order
        fields = (
            "id",
            "order_number",
            "created_at",
            "subtotal",
            "total_amount",
            "status",
        )
        read_only_fields = fields


class AdminCustomerDetailSerializer(serializers.ModelSerializer):
    full_name = serializers.SerializerMethodField()
    recent_orders = serializers.SerializerMethodField()
    total_orders = serializers.IntegerField(read_only=True)
    total_paid_amount = serializers.DecimalField(
        max_digits=22,
        decimal_places=2,
        read_only=True,
    )

    class Meta:
        model = User
        fields = (
            "id",
            "full_name",
            "email",
            "phone",
            "date_joined",
            "is_active",
            "total_orders",
            "total_paid_amount",
            "recent_orders",
        )
        read_only_fields = fields

    def get_full_name(self, user):
        return user.get_full_name().strip() or user.email

    def get_recent_orders(self, user):
        recent = user.orders.order_by("-created_at", "-id")[:8]
        return AdminCustomerRecentOrderSerializer(recent, many=True).data


class SafeUserSerializer(serializers.ModelSerializer):
    full_name = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = ("id", "email", "full_name", "role")

    def get_full_name(self, user):
        return user.get_full_name().strip() or user.email


class RegistrationSerializer(serializers.Serializer):
    full_name = serializers.CharField(max_length=150)
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True, trim_whitespace=False)
    confirm_password = serializers.CharField(write_only=True, trim_whitespace=False)
    role = serializers.CharField(required=False, write_only=True)

    def validate_email(self, value):
        normalized_email = User.objects.normalize_email(value).casefold()
        if User.objects.filter(email__iexact=normalized_email).exists():
            raise serializers.ValidationError("An account with this email already exists.")
        return normalized_email

    def validate_role(self, value):
        if value.casefold() != User.Role.CUSTOMER:
            raise serializers.ValidationError("Public registration is limited to customers.")
        return User.Role.CUSTOMER

    def validate(self, attrs):
        if attrs["password"] != attrs["confirm_password"]:
            raise serializers.ValidationError(
                {"confirm_password": "The passwords do not match."}
            )
        try:
            password_validation.validate_password(
                attrs["password"], user=User(email=attrs["email"])
            )
        except DjangoValidationError as exc:
            raise serializers.ValidationError({"password": list(exc.messages)}) from exc
        return attrs

    def create(self, validated_data):
        full_name = validated_data["full_name"].strip()
        name_parts = full_name.split(maxsplit=1)
        first_name = name_parts[0] if name_parts else ""
        last_name = name_parts[1] if len(name_parts) > 1 else ""
        email = validated_data["email"]
        try:
            with transaction.atomic():
                return User.objects.create_user(
                    email=email,
                    password=validated_data["password"],
                    first_name=first_name,
                    last_name=last_name,
                    role=User.Role.CUSTOMER,
                )
        except IntegrityError as exc:
            if User.objects.filter(email__iexact=email).exists():
                raise serializers.ValidationError(
                    {"email": "An account with this email already exists."}
                ) from exc
            raise


class LoginSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True, trim_whitespace=False)

    default_error_messages = {
        "invalid_credentials": "Unable to sign in with those credentials."
    }

    def validate(self, attrs):
        request = self.context.get("request")
        user = authenticate(
            request=request,
            email=attrs["email"].casefold(),
            password=attrs["password"],
        )
        if user is None:
            raise AuthenticationFailed(self.error_messages["invalid_credentials"])
        attrs["user"] = user
        return attrs
