from decimal import Decimal
from datetime import datetime, timedelta
import uuid

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from django.db.models import Count, DecimalField, F, OuterRef, Prefetch, Q, Subquery, Sum, Value
from django.db.models.functions import Coalesce, Concat
from django.db.models.functions import TruncDate, TruncMonth
from django.db.models.deletion import ProtectedError
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.utils.dateparse import parse_date
from rest_framework import generics, status
from rest_framework.authtoken.models import Token
from rest_framework.exceptions import ValidationError
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .authentication import is_token_expired
from .models import (
    Bill,
    ACTIVE_ORDER_STATUSES,
    MAX_CART_QUANTITY,
    Cart,
    CartItem,
    Category,
    FoodItem,
    Order,
    OrderItem,
    Payment,
    RestaurantTable,
    User,
    generate_payment_reference,
)
from .permissions import IsAdmin, IsAdminOrReadOnly, IsCustomer
from .serializers import (
    AdminCustomerDetailSerializer,
    AdminCustomerListSerializer,
    AdminCustomerUpdateSerializer,
    BillSerializer,
    CartAddSerializer,
    CartQuantitySerializer,
    CartSerializer,
    CategorySerializer,
    FoodAvailabilitySerializer,
    FoodItemSerializer,
    LoginSerializer,
    OrderListSerializer,
    OrderSerializer,
    OrderStatusUpdateSerializer,
    PlaceOrderSerializer,
    PaymentCreateSerializer,
    PaymentHistorySerializer,
    RegistrationSerializer,
    RestaurantTableSerializer,
    SafeUserSerializer,
    TableStatusSerializer,
)


def get_cart_for_user(user):
    cart, _ = Cart.objects.get_or_create(user=user)
    return Cart.objects.prefetch_related("items__food").get(pk=cart.pk)


class CategoryListCreateView(generics.ListCreateAPIView):
    queryset = Category.objects.all()
    serializer_class = CategorySerializer
    permission_classes = [IsAdminOrReadOnly]


class CategoryDetailView(generics.RetrieveUpdateDestroyAPIView):
    queryset = Category.objects.all()
    serializer_class = CategorySerializer
    permission_classes = [IsAdmin]

    def destroy(self, request, *args, **kwargs):
        category = self.get_object()
        try:
            self.perform_destroy(category)
        except ProtectedError:
            return Response(
                {
                    "detail": (
                        "This category is in use and cannot be deleted. "
                        "Remove or reassign its food items first."
                    )
                },
                status=status.HTTP_409_CONFLICT,
            )
        return Response(status=status.HTTP_204_NO_CONTENT)


class FoodListCreateView(generics.ListCreateAPIView):
    serializer_class = FoodItemSerializer
    permission_classes = [IsAdminOrReadOnly]

    def get_queryset(self):
        queryset = FoodItem.objects.select_related("category").all()
        if not IsAdmin().has_permission(self.request, self):
            queryset = queryset.filter(is_available=True)

        category_id = self.request.query_params.get("category")
        if category_id:
            try:
                category_id = int(category_id)
            except ValueError:
                return queryset.none()
            if category_id < 1:
                return queryset.none()
            queryset = queryset.filter(category_id=category_id)

        search = self.request.query_params.get("search", "").strip()
        if search:
            queryset = queryset.filter(name__icontains=search)

        if IsAdmin().has_permission(self.request, self):
            availability = self.request.query_params.get("is_available")
            if availability == "true":
                queryset = queryset.filter(is_available=True)
            elif availability == "false":
                queryset = queryset.filter(is_available=False)

        ordering = self.request.query_params.get("ordering")
        if ordering in {"name", "-name", "price", "-price"}:
            queryset = queryset.order_by(ordering)
        return queryset


class FoodDetailView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class = FoodItemSerializer
    permission_classes = [IsAdminOrReadOnly]

    def get_queryset(self):
        queryset = FoodItem.objects.select_related("category").all()
        if not IsAdmin().has_permission(self.request, self):
            queryset = queryset.filter(is_available=True)
        return queryset


class FoodAvailabilityView(APIView):
    permission_classes = [IsAdmin]

    def patch(self, request, pk):
        food = get_object_or_404(
            FoodItem.objects.select_related("category"),
            pk=pk,
        )

        serializer = FoodAvailabilitySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        food.is_available = serializer.validated_data["is_available"]
        food.save(update_fields=["is_available", "updated_at"])
        return Response(FoodItemSerializer(food).data)


class RestaurantTableListCreateView(generics.ListCreateAPIView):
    queryset = RestaurantTable.objects.all()
    serializer_class = RestaurantTableSerializer
    permission_classes = [IsAdmin]


class AvailableRestaurantTableListView(generics.ListAPIView):
    serializer_class = RestaurantTableSerializer
    permission_classes = [IsAuthenticated, IsCustomer]

    def get_queryset(self):
        return RestaurantTable.objects.filter(
            status=RestaurantTable.Status.AVAILABLE,
        ).exclude(
            orders__status__in=ACTIVE_ORDER_STATUSES,
        ).distinct()


class RestaurantTableDetailView(generics.RetrieveUpdateDestroyAPIView):
    queryset = RestaurantTable.objects.all()
    serializer_class = RestaurantTableSerializer
    permission_classes = [IsAdmin]

    def destroy(self, request, *args, **kwargs):
        table = self.get_object()
        try:
            self.perform_destroy(table)
        except ProtectedError:
            return Response(
                {
                    "detail": (
                        "This table is linked to existing records and cannot be "
                        "deleted until those records are resolved."
                    )
                },
                status=status.HTTP_409_CONFLICT,
            )
        return Response(status=status.HTTP_204_NO_CONTENT)


class RestaurantTableStatusView(APIView):
    permission_classes = [IsAdmin]

    def patch(self, request, pk):
        table = get_object_or_404(RestaurantTable, pk=pk)
        serializer = TableStatusSerializer(
            data=request.data,
            context={"table": table},
        )
        serializer.is_valid(raise_exception=True)
        table.status = serializer.validated_data["status"]
        table.save(update_fields=["status", "updated_at"])
        return Response(RestaurantTableSerializer(table).data)


class CartView(APIView):
    permission_classes = [IsAuthenticated, IsCustomer]

    def get(self, request):
        cart = get_cart_for_user(request.user)
        return Response(CartSerializer(cart, context={"request": request}).data)


class CartAddView(APIView):
    permission_classes = [IsAuthenticated, IsCustomer]

    def post(self, request):
        serializer = CartAddSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        food_id = serializer.validated_data["food_id"]
        quantity = serializer.validated_data["quantity"]

        with transaction.atomic():
            User.objects.select_for_update().get(pk=request.user.pk)
            cart, _ = Cart.objects.select_for_update().get_or_create(
                user=request.user
            )
            food = get_object_or_404(
                FoodItem.objects.select_for_update(),
                pk=food_id,
            )
            if not food.is_available:
                raise ValidationError(
                    {"food_id": "This food item is not currently available."}
                )

            item, created = CartItem.objects.get_or_create(
                cart=cart,
                food=food,
                defaults={"quantity": quantity},
            )
            if not created:
                updated = CartItem.objects.filter(
                    pk=item.pk,
                    quantity__lte=MAX_CART_QUANTITY - quantity,
                ).update(
                    quantity=F("quantity") + quantity,
                    updated_at=timezone.now(),
                )
                if not updated:
                    raise ValidationError(
                        {"quantity": "The requested quantity exceeds the maximum."}
                    )
            cart.save(update_fields=["updated_at"])

        cart = get_cart_for_user(request.user)
        return Response(CartSerializer(cart, context={"request": request}).data)


class CartItemDetailView(APIView):
    permission_classes = [IsAuthenticated, IsCustomer]

    def patch(self, request, pk):
        serializer = CartQuantitySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        with transaction.atomic():
            cart = get_object_or_404(
                Cart.objects.select_for_update(),
                user=request.user,
            )
            item = get_object_or_404(
                CartItem.objects.select_for_update().select_related("food"),
                pk=pk,
                cart=cart,
            )
            item.quantity = serializer.validated_data["quantity"]
            item.save(update_fields=["quantity", "updated_at"])
            cart.save(update_fields=["updated_at"])

        cart = get_cart_for_user(request.user)
        return Response(CartSerializer(cart, context={"request": request}).data)

    def delete(self, request, pk):
        with transaction.atomic():
            cart = get_object_or_404(
                Cart.objects.select_for_update(),
                user=request.user,
            )
            item = get_object_or_404(
                CartItem.objects.select_for_update(),
                pk=pk,
                cart=cart,
            )
            item.delete()
            cart.save(update_fields=["updated_at"])

        cart = get_cart_for_user(request.user)
        return Response(CartSerializer(cart, context={"request": request}).data)


class CartClearView(APIView):
    permission_classes = [IsAuthenticated, IsCustomer]

    def delete(self, request):
        with transaction.atomic():
            cart, _ = Cart.objects.select_for_update().get_or_create(
                user=request.user
            )
            CartItem.objects.filter(cart=cart).delete()
            cart.save(update_fields=["updated_at"])

        cart = get_cart_for_user(request.user)
        return Response(
            {
                "message": "Cart cleared successfully.",
                "cart": CartSerializer(cart, context={"request": request}).data,
            }
        )


class OrderPagination(PageNumberPagination):
    page_size = 10
    page_size_query_param = "page_size"
    max_page_size = 100


def order_queryset():
    item_queryset = OrderItem.objects.select_related("food")
    return (
        Order.objects.select_related("customer", "table")
        .prefetch_related(Prefetch("items", queryset=item_queryset))
        .order_by("-created_at", "-id")
    )


def create_order_from_cart(customer, table_id):
    with transaction.atomic():
        table = (
            RestaurantTable.objects.select_for_update()
            .filter(pk=table_id)
            .first()
        )
        if table is None:
            raise ValidationError({"table_id": "Select a valid restaurant table."})
        if table.status != RestaurantTable.Status.AVAILABLE:
            raise ValidationError(
                {"table_id": "This table is no longer available. Choose another table."}
            )

        cart = Cart.objects.select_for_update().filter(user=customer).first()
        if cart is None:
            raise ValidationError({"cart": "Your cart is empty."})

        cart_items = list(
            CartItem.objects.select_for_update()
            .select_related("food")
            .filter(cart=cart)
            .order_by("id")
        )
        if not cart_items:
            raise ValidationError({"cart": "Your cart is empty."})

        unavailable = [
            item.food.name
            for item in cart_items
            if not item.food.is_available
        ]
        if unavailable:
            raise ValidationError(
                {
                    "items": [
                        f"{name} is no longer available and must be removed "
                        "before placing the order."
                        for name in unavailable
                    ]
                }
            )

        if any(item.quantity < 1 for item in cart_items):
            raise ValidationError(
                {"items": "Cart item quantities must be greater than zero."}
            )

        line_subtotals = [
            item.food.price * item.quantity
            for item in cart_items
        ]
        subtotal = sum(line_subtotals, Decimal("0.00"))
        try:
            order = Order.objects.create(
                customer=customer,
                table=table,
                subtotal=subtotal,
                total_amount=subtotal,
            )
        except DjangoValidationError as exc:
            raise ValidationError(
                getattr(exc, "message_dict", {"table_id": exc.messages})
            ) from exc

        for cart_item in cart_items:
            OrderItem.objects.create(
                order=order,
                food=cart_item.food,
                food_name=cart_item.food.name,
                quantity=cart_item.quantity,
                unit_price=cart_item.food.price,
            )

        CartItem.objects.filter(cart=cart).delete()
        cart.save(update_fields=["updated_at"])

    return order_queryset().get(pk=order.pk)


class CustomerOrderListCreateView(generics.ListCreateAPIView):
    permission_classes = [IsAuthenticated, IsCustomer]
    serializer_class = OrderListSerializer
    pagination_class = OrderPagination

    def get_queryset(self):
        return order_queryset().filter(customer=self.request.user)

    def create(self, request, *args, **kwargs):
        request_serializer = PlaceOrderSerializer(data=request.data)
        request_serializer.is_valid(raise_exception=True)
        order = create_order_from_cart(
            request.user,
            request_serializer.validated_data["table_id"],
        )
        serializer = OrderSerializer(
            order,
            context=self.get_serializer_context(),
        )
        return Response(serializer.data, status=status.HTTP_201_CREATED)


class CustomerOrderDetailView(generics.RetrieveAPIView):
    permission_classes = [IsAuthenticated, IsCustomer]
    serializer_class = OrderSerializer

    def get_queryset(self):
        return order_queryset().filter(customer=self.request.user)


class AdminOrderListView(generics.ListAPIView):
    permission_classes = [IsAdmin]
    serializer_class = OrderListSerializer
    pagination_class = OrderPagination

    def get_queryset(self):
        return order_queryset()

    def filter_queryset(self, queryset):
        queryset = super().filter_queryset(queryset)
        search = self.request.query_params.get("search", "").strip()
        if search:
            queryset = queryset.filter(
                Q(order_number__icontains=search)
                | Q(customer__email__icontains=search)
                | Q(customer__first_name__icontains=search)
                | Q(customer__last_name__icontains=search)
            )

        selected_status = self.request.query_params.get("status", "").strip()
        if selected_status:
            if selected_status not in Order.Status.values:
                raise ValidationError(
                    {"status": "Select a valid order status."}
                )
            queryset = queryset.filter(status=selected_status)

        date_from_value = self.request.query_params.get("date_from", "").strip()
        date_to_value = self.request.query_params.get("date_to", "").strip()
        date_from = parse_date(date_from_value) if date_from_value else None
        date_to = parse_date(date_to_value) if date_to_value else None
        if date_from_value and date_from is None:
            raise ValidationError({"date_from": "Enter a valid date."})
        if date_to_value and date_to is None:
            raise ValidationError({"date_to": "Enter a valid date."})
        if date_from and date_to and date_from > date_to:
            raise ValidationError(
                {"date_to": "The end date must be on or after the start date."}
            )
        if date_from:
            queryset = queryset.filter(created_at__date__gte=date_from)
        if date_to:
            queryset = queryset.filter(created_at__date__lte=date_to)
        return queryset

    def list(self, request, *args, **kwargs):
        response = super().list(request, *args, **kwargs)
        queryset = self.filter_queryset(self.get_queryset())
        response.data["stats"] = queryset.aggregate(
            total_orders=Count("id"),
            pending_orders=Count(
                "id",
                filter=Q(status=Order.Status.PENDING),
            ),
            preparing_orders=Count(
                "id",
                filter=Q(status=Order.Status.PREPARING),
            ),
            completed_orders=Count(
                "id",
                filter=Q(status=Order.Status.COMPLETED),
            ),
            cancelled_orders=Count(
                "id",
                filter=Q(status=Order.Status.CANCELLED),
            ),
        )
        return response


class AdminOrderDetailView(generics.RetrieveAPIView):
    permission_classes = [IsAdmin]
    serializer_class = OrderSerializer
    queryset = order_queryset()


class AdminOrderStatusUpdateView(APIView):
    permission_classes = [IsAdmin]

    def patch(self, request, pk):
        serializer = OrderStatusUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        try:
            with transaction.atomic():
                order = get_object_or_404(
                    Order.objects.select_for_update(),
                    pk=pk,
                )
                order.status = serializer.validated_data["status"]
                order.save(update_fields=["status", "updated_at"])
        except DjangoValidationError as exc:
            raise ValidationError(
                getattr(exc, "message_dict", {"status": exc.messages})
            ) from exc

        order = order_queryset().get(pk=order.pk)
        return Response(
            OrderSerializer(order, context={"request": request}).data
        )


def admin_customer_queryset():
    paid_total = (
        Payment.objects.filter(
            customer=OuterRef("pk"),
            status=Payment.Status.PAID,
        )
        .exclude(order__status=Order.Status.CANCELLED)
        .values("customer")
        .annotate(total=Sum("amount"))
        .values("total")
    )
    return (
        User.objects.filter(role=User.Role.CUSTOMER)
        .annotate(
            total_orders=Count("orders", distinct=True),
            total_paid_amount=Coalesce(
                Subquery(
                    paid_total,
                    output_field=DecimalField(max_digits=22, decimal_places=2),
                ),
                Value(
                    Decimal("0.00"),
                    output_field=DecimalField(max_digits=22, decimal_places=2),
                ),
                output_field=DecimalField(max_digits=22, decimal_places=2),
            ),
        )
        .prefetch_related(
            Prefetch(
                "orders",
                queryset=Order.objects.order_by("-created_at", "-id")[:8],
                to_attr="recent_orders_preview",
            )
        )
    )


class AdminCustomerListView(generics.ListAPIView):
    permission_classes = [IsAdmin]
    serializer_class = AdminCustomerListSerializer
    pagination_class = OrderPagination

    def get_queryset(self):
        queryset = admin_customer_queryset().annotate(
            full_name_search=Concat(
                "first_name",
                Value(" "),
                "last_name",
            )
        )
        search = self.request.query_params.get("search", "").strip()
        if search:
            queryset = queryset.filter(
                Q(email__icontains=search)
                | Q(first_name__icontains=search)
                | Q(last_name__icontains=search)
                | Q(full_name_search__icontains=search)
            )

        ordering = self.request.query_params.get("ordering", "-date_joined").strip()
        allowed = {
            "date_joined",
            "-date_joined",
            "email",
            "-email",
            "first_name",
            "-first_name",
            "total_orders",
            "-total_orders",
            "total_paid_amount",
            "-total_paid_amount",
        }
        if ordering not in allowed:
            raise ValidationError(
                {"ordering": "Choose a supported customer ordering."}
            )
        return queryset.order_by(ordering)


class AdminCustomerDetailUpdateView(generics.RetrieveUpdateAPIView):
    permission_classes = [IsAdmin]
    queryset = admin_customer_queryset()
    http_method_names = ["get", "patch", "head", "options"]

    def get_serializer_class(self):
        if self.request.method == "PATCH":
            return AdminCustomerUpdateSerializer
        return AdminCustomerDetailSerializer

    def update(self, request, *args, **kwargs):
        allowed_fields = {"full_name", "phone", "is_active"}
        invalid_fields = set(request.data) - allowed_fields
        if invalid_fields:
            raise ValidationError(
                {
                    field: "This field cannot be changed from the customer endpoint."
                    for field in sorted(invalid_fields)
                }
            )
        response = super().update(request, *args, **kwargs)
        if response.status_code == 200:
            customer = admin_customer_queryset().get(pk=kwargs["pk"])
            response.data = AdminCustomerDetailSerializer(
                customer,
                context={"request": request},
            ).data
        return response


def dashboard_period_bounds(period):
    now = timezone.localtime()
    today = now.date()
    valid_periods = {"7days", "30days", "90days", "this_year"}
    if period not in valid_periods:
        raise ValidationError(
            {"period": "Choose 7days, 30days, 90days, or this_year."}
        )
    if period == "this_year":
        start = today.replace(month=1, day=1)
    else:
        days = int(period.replace("days", ""))
        start = today - timedelta(days=days - 1)
    start_datetime = timezone.make_aware(
        datetime.combine(start, datetime.min.time()),
        timezone.get_current_timezone(),
    )
    end_datetime = timezone.make_aware(
        datetime.combine(
            today + timedelta(days=1),
            datetime.min.time(),
        ),
        timezone.get_current_timezone(),
    )
    return start_datetime, end_datetime, today


def start_of_today(now):
    local_date = timezone.localtime(now).date()
    return timezone.make_aware(
        datetime.combine(local_date, datetime.min.time()),
        timezone.get_current_timezone(),
    )


def money_string(value):
    if value is None:
        return "0.00"
    return str(Decimal(value).quantize(Decimal("0.01")))


def build_sales_chart(payments, period, start_datetime, end_datetime):
    if period == "this_year":
        grouped = (
            payments.annotate(month=TruncMonth("paid_at"))
            .values("month")
            .annotate(total=Sum("amount"))
            .order_by("month")
        )
        totals = {}
        for row in grouped:
            month = timezone.localtime(row["month"]).strftime("%Y-%m") if row["month"] else ""
            totals[month] = row["total"] or Decimal("0.00")
        today = timezone.localdate()
        chart = []
        for month_index in range(1, 13):
            month_date = today.replace(month=month_index, day=1)
            key = month_date.strftime("%Y-%m")
            chart.append(
                {
                    "date": month_date.strftime("%b"),
                    "sales": money_string(totals.get(key, Decimal("0.00"))),
                }
            )
        return chart

    grouped = (
        payments.annotate(date=TruncDate("paid_at"))
        .values("date")
        .annotate(total=Sum("amount"))
        .order_by("date")
    )
    totals = {row["date"].isoformat(): row["total"] or Decimal("0.00") for row in grouped}
    start_date = timezone.localtime(start_datetime).date()
    end_date = timezone.localtime(end_datetime - timedelta(microseconds=1)).date()
    chart = []
    current = start_date
    while current <= end_date:
        chart.append(
            {
                "date": current.isoformat(),
                "sales": money_string(totals.get(current.isoformat(), Decimal("0.00"))),
            }
        )
        current += timedelta(days=1)
    return chart


def completed_paid_payments():
    # Sales are paid payments of non-cancelled orders.
    return Payment.objects.filter(
        status=Payment.Status.PAID,
        order__status__in=[
            status_value
            for status_value in Order.Status.values
            if status_value != Order.Status.CANCELLED
        ],
    ).select_related("order", "bill")


class AdminDashboardView(APIView):
    permission_classes = [IsAdmin]

    def get(self, request):
        period = request.query_params.get("period", "30days")
        start_datetime, end_datetime, today = dashboard_period_bounds(period)
        now = timezone.localtime()

        food_items = FoodItem.objects.all()
        categories = Category.objects.all()
        customers = User.objects.filter(role=User.Role.CUSTOMER)
        orders = Order.objects.all()

        paid_payments = completed_paid_payments()
        total_sales = paid_payments.aggregate(total=Sum("amount"))["total"] or Decimal("0.00")
        today_sales = paid_payments.filter(
            paid_at__gte=timezone.make_aware(
                datetime.combine(today, datetime.min.time()),
                timezone.get_current_timezone(),
            ),
            paid_at__lt=end_datetime,
        ).aggregate(total=Sum("amount"))["total"] or Decimal("0.00")

        order_status_counts = {
            status_value: orders.filter(status=status_value).count()
            for status_value in Order.Status.values
        }

        recent_orders = (
            orders.select_related("customer")
            .prefetch_related("payments")
            .order_by("-created_at", "-id")[:10]
        )
        recent_data = []
        for order in recent_orders:
            paid = any(
                payment.status == Payment.Status.PAID
                for payment in order.payments.all()
            )
            pending = any(
                payment.status == Payment.Status.PENDING
                for payment in order.payments.all()
            )
            payment_status = "paid" if paid else ("pending" if pending else "unpaid")
            customer_name = order.customer.get_full_name().strip() or order.customer.email
            recent_data.append(
                {
                    "id": order.id,
                    "order_number": order.order_number,
                    "customer_name": customer_name,
                    "created_at": order.created_at,
                    "total_amount": order.total_amount,
                    "payment_status": payment_status,
                    "status": order.status,
                }
            )

        category_distribution = [
            {
                "category": category.name,
                "count": category.foods.count(),
            }
            for category in categories
            if category.foods.exists()
        ]

        period_payments = paid_payments.filter(
            paid_at__gte=start_datetime,
            paid_at__lt=end_datetime,
        )
        sales_chart = build_sales_chart(period_payments, period, start_datetime, end_datetime)

        available_tables = RestaurantTable.objects.filter(
            status=RestaurantTable.Status.AVAILABLE
        ).count()
        reserved_tables = RestaurantTable.objects.filter(
            status=RestaurantTable.Status.RESERVED
        ).count()
        occupied_tables = RestaurantTable.objects.filter(
            status=RestaurantTable.Status.OCCUPIED
        ).count()

        return Response(
            {
                "total_food_items": food_items.count(),
                "available_food_items": food_items.filter(is_available=True).count(),
                "unavailable_food_items": food_items.filter(is_available=False).count(),
                "total_categories": categories.count(),
                "total_customers": customers.count(),
                "total_orders": orders.count(),
                "today_orders": orders.filter(created_at__gte=start_of_today(now), created_at__lt=end_datetime).count(),
                "order_status_counts": order_status_counts,
                "total_sales": money_string(total_sales),
                "today_sales": money_string(today_sales),
                "paid_payments": paid_payments.count(),
                "pending_payments": Payment.objects.filter(status=Payment.Status.PENDING).count(),
                "available_tables": available_tables,
                "reserved_tables": reserved_tables,
                "occupied_tables": occupied_tables,
                "recent_orders": recent_data,
                "sales_chart": sales_chart,
                "orders_chart": [
                    {"status": key.replace("_", " ").title(), "count": value}
                    for key, value in order_status_counts.items()
                ],
                "category_distribution": category_distribution,
                "period": period,
            }
        )


class AdminSalesReportView(APIView):
    permission_classes = [IsAdmin]

    def get(self, request):
        period = request.query_params.get("period", "30days")
        start_datetime, end_datetime, _ = dashboard_period_bounds(period)
        paid_payments = completed_paid_payments().filter(
            paid_at__gte=start_datetime,
            paid_at__lt=end_datetime,
        )

        total_completed_sales = (
            paid_payments.aggregate(total=Sum("amount"))["total"]
            or Decimal("0.00")
        )
        paid_order_ids = paid_payments.values_list("order_id", flat=True).distinct()
        paid_order_count = paid_order_ids.count()
        average_order_value = (
            total_completed_sales / paid_order_count
            if paid_order_count
            else Decimal("0.00")
        )
        average_order_value = average_order_value.quantize(Decimal("0.01"))

        order_summary = {
            status_value: Order.objects.filter(
                status=status_value,
                created_at__gte=start_datetime,
                created_at__lt=end_datetime,
            ).count()
            for status_value in Order.Status.values
        }
        payment_method_breakdown = {
            method_value: money_string(
                paid_payments.filter(payment_method=method_value).aggregate(
                    total=Sum("amount")
                )["total"]
                or Decimal("0.00")
            )
            for method_value in Payment.PaymentMethod.values
        }

        return Response(
            {
                "period": period,
                "total_completed_sales": money_string(total_completed_sales),
                "total_paid_orders": paid_order_count,
                "average_order_value": money_string(average_order_value),
                "sales_chart": build_sales_chart(
                    paid_payments,
                    period,
                    start_datetime,
                    end_datetime,
                ),
                "order_summary": order_summary,
                "payment_method_breakdown": payment_method_breakdown,
            }
        )


class GenerateBillView(APIView):
    permission_classes = [IsAuthenticated, IsCustomer]

    def post(self, request, order_id):
        with transaction.atomic():
            order = get_object_or_404(
                Order.objects.select_for_update().prefetch_related("items"),
                pk=order_id,
                customer=request.user,
            )
            existing = Bill.objects.select_for_update().filter(order=order).first()
            if existing:
                data = BillSerializer(existing, context={"request": request}).data
                return Response(data, status=status.HTTP_200_OK)

            if order.status == Order.Status.CANCELLED:
                raise ValidationError(
                    {"order": "Cancelled orders are not eligible for billing."}
                )

            items = list(order.items.all())
            if not items:
                raise ValidationError(
                    {"order": "This order has no items and cannot be billed."}
                )

            subtotal = sum(
                (
                    Decimal(str(item.unit_price)) * item.quantity
                    for item in items
                ),
                Decimal("0.00"),
            )
            zero = Decimal("0.00")
            if subtotal != order.subtotal or subtotal != order.total_amount:
                raise ValidationError(
                    {
                        "order": (
                            "The order financial records do not match its item "
                            "prices. The bill was not generated."
                        )
                    }
                )

            bill = Bill.objects.create(
                order=order,
                customer=request.user,
                subtotal=subtotal,
                tax_amount=zero,
                discount_amount=zero,
                delivery_charge=zero,
                total_amount=subtotal,
            )

        data = BillSerializer(
            Bill.objects.select_related("order", "customer")
            .prefetch_related("order__items__food")
            .get(pk=bill.pk),
            context={"request": request},
        ).data
        return Response(data, status=status.HTTP_201_CREATED)


class CustomerBillDetailView(generics.RetrieveAPIView):
    permission_classes = [IsAuthenticated, IsCustomer]
    serializer_class = BillSerializer

    def get_queryset(self):
        return (
            Bill.objects.select_related("order", "customer")
            .prefetch_related("order__items__food")
            .filter(customer=self.request.user)
        )


class AdminBillDetailView(generics.RetrieveAPIView):
    permission_classes = [IsAdmin]
    serializer_class = BillSerializer
    queryset = (
        Bill.objects.select_related("order", "customer")
        .prefetch_related("order__items__food")
    )


class CreatePaymentView(APIView):
    permission_classes = [IsAuthenticated, IsCustomer]

    def get(self, request):
        payments = (
            Payment.objects.select_related("order", "bill", "customer")
            .filter(customer=request.user)
            .order_by("-created_at", "-id")
        )
        page = PaymentPagination()
        result_page = page.paginate_queryset(payments, request, view=self)
        serializer = PaymentHistorySerializer(
            result_page,
            many=True,
            context={"request": request},
        )
        return page.get_paginated_response(serializer.data)

    def post(self, request):
        serializer = PaymentCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        bill_id = serializer.validated_data.get("bill_id")
        order_id = serializer.validated_data.get("order_id")

        with transaction.atomic():
            bill_queryset = (
                Bill.objects.select_for_update()
                .select_related("order", "customer")
            )
            if bill_id:
                bill = get_object_or_404(bill_queryset, pk=bill_id, customer=request.user)
            else:
                bill = get_object_or_404(
                    bill_queryset,
                    order_id=order_id,
                    customer=request.user,
                )

            if bill.order.status == Order.Status.CANCELLED:
                raise ValidationError(
                    {"bill_id": "A bill for a cancelled order is not payable."}
                )
            if bill.payments.select_for_update().filter(status=Payment.Status.PAID).exists():
                raise ValidationError(
                    {"bill_id": "This bill has already been paid."},
                    code="duplicate",
                )

            payment = Payment.objects.create(
                payment_reference=generate_payment_reference(),
                order=bill.order,
                bill=bill,
                customer=request.user,
                payment_method=serializer.validated_data["payment_method"],
                amount=bill.total_amount,
                status=Payment.Status.PAID,
                transaction_id=f"SIM-{uuid.uuid4().hex.upper()}",
                paid_at=timezone.now(),
            )

        result = Payment.objects.select_related(
            "order",
            "bill",
            "customer",
        ).get(pk=payment.pk)
        return Response(
            PaymentHistorySerializer(result, context={"request": request}).data,
            status=status.HTTP_201_CREATED,
        )


class PaymentPagination(PageNumberPagination):
    page_size = 10
    page_size_query_param = "page_size"
    max_page_size = 100


class CustomerPaymentListView(generics.ListAPIView):
    permission_classes = [IsAuthenticated, IsCustomer]
    serializer_class = PaymentHistorySerializer
    pagination_class = PaymentPagination

    def get_queryset(self):
        return (
            Payment.objects.select_related("order", "bill", "customer")
            .filter(customer=self.request.user)
            .order_by("-created_at", "-id")
        )


class CustomerPaymentDetailView(generics.RetrieveAPIView):
    permission_classes = [IsAuthenticated, IsCustomer]
    serializer_class = PaymentHistorySerializer

    def get_queryset(self):
        return Payment.objects.select_related(
            "order",
            "bill",
            "customer",
        ).filter(customer=self.request.user)


class AdminPaymentListView(generics.ListAPIView):
    permission_classes = [IsAdmin]
    serializer_class = PaymentHistorySerializer
    pagination_class = PaymentPagination

    def get_queryset(self):
        queryset = Payment.objects.select_related(
            "order",
            "bill",
            "customer",
        ).order_by("-created_at", "-id")
        search = self.request.query_params.get("search", "").strip()
        if search:
            queryset = queryset.filter(
                Q(payment_reference__icontains=search)
                | Q(order__order_number__icontains=search)
                | Q(bill__bill_number__icontains=search)
                | Q(customer__email__icontains=search)
            )
        payment_method = self.request.query_params.get("payment_method", "").strip()
        if payment_method:
            if payment_method not in Payment.PaymentMethod.values:
                raise ValidationError(
                    {"payment_method": "Select a valid payment method."}
                )
            queryset = queryset.filter(payment_method=payment_method)
        selected_status = self.request.query_params.get("status", "").strip()
        if selected_status:
            if selected_status not in Payment.Status.values:
                raise ValidationError({"status": "Select a valid payment status."})
            queryset = queryset.filter(status=selected_status)
        date_from_value = self.request.query_params.get("date_from", "").strip()
        date_to_value = self.request.query_params.get("date_to", "").strip()
        date_from = parse_date(date_from_value) if date_from_value else None
        date_to = parse_date(date_to_value) if date_to_value else None
        if date_from_value and date_from is None:
            raise ValidationError({"date_from": "Enter a valid date."})
        if date_to_value and date_to is None:
            raise ValidationError({"date_to": "Enter a valid date."})
        if date_from and date_to and date_from > date_to:
            raise ValidationError(
                {"date_to": "The end date must be on or after the start date."}
            )
        if date_from:
            queryset = queryset.filter(created_at__date__gte=date_from)
        if date_to:
            queryset = queryset.filter(created_at__date__lte=date_to)
        return queryset

    def list(self, request, *args, **kwargs):
        response = super().list(request, *args, **kwargs)
        all_payments = Payment.objects.all()
        response.data["stats"] = {
            "total_bills": Bill.objects.count(),
            "total_payments": all_payments.count(),
            "paid_payments": all_payments.filter(status=Payment.Status.PAID).count(),
            "pending_payments": all_payments.filter(status=Payment.Status.PENDING).count(),
            "total_paid_amount": str(
                all_payments.filter(status=Payment.Status.PAID).aggregate(
                    total=Sum("amount")
                )["total"]
                or Decimal("0.00")
            ),
        }
        return response


class AdminPaymentDetailView(generics.RetrieveAPIView):
    permission_classes = [IsAdmin]
    serializer_class = PaymentHistorySerializer
    queryset = Payment.objects.select_related("order", "bill", "customer")


class RegisterView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = RegistrationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        return Response(
            SafeUserSerializer(user).data,
            status=status.HTTP_201_CREATED,
        )


class LoginView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = LoginSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        user = serializer.validated_data["user"]
        with transaction.atomic():
            token = Token.objects.select_for_update().filter(user=user).first()
            if token is not None and is_token_expired(token):
                token.delete()
            token, _ = Token.objects.get_or_create(user=user)
        return Response(
            {"token": token.key, "user": SafeUserSerializer(user).data},
            status=status.HTTP_200_OK,
        )


class LogoutView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        request.auth.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class ProfileView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response(SafeUserSerializer(request.user).data)


class AdminAccessCheckView(APIView):
    permission_classes = [IsAdmin]

    def get(self, request):
        return Response({"detail": "Administrator access confirmed."})


class CustomerAccessCheckView(APIView):
    permission_classes = [IsCustomer]

    def get(self, request):
        return Response({"detail": "Customer access confirmed."})
