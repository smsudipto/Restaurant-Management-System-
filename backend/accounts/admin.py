from django.contrib import admin
from django.contrib.admin import AdminSite
from django.contrib.auth.admin import UserAdmin as DjangoUserAdmin
from django.utils.html import format_html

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
    User,
)


class RoleProtectedAdminSite(AdminSite):
    def has_permission(self, request):
        return (
            super().has_permission(request)
            and request.user.role == User.Role.ADMIN
        )


admin_site = RoleProtectedAdminSite(name="admin")
admin_site.site_header = "Gather & Grain Administration"
admin_site.site_title = "Gather & Grain Admin"
admin_site.index_title = "Restaurant management"


@admin.register(User, site=admin_site)
class UserAdmin(DjangoUserAdmin):
    fieldsets = (
        (None, {"fields": ("email", "password")}),
        ("Personal information", {"fields": ("first_name", "last_name")}),
        (
            "Role and access",
            {
                "fields": (
                    "role",
                    "is_active",
                    "is_staff",
                    "is_superuser",
                    "groups",
                    "user_permissions",
                )
            },
        ),
        ("Important dates", {"fields": ("last_login", "date_joined")}),
    )
    list_display = (
        "id",
        "email",
        "first_name",
        "last_name",
        "role",
        "is_active",
        "is_staff",
        "date_joined",
    )
    list_filter = ("role", "is_active", "is_staff")
    search_fields = ("email", "first_name", "last_name")
    ordering = ("email",)
    readonly_fields = (
        "role",
        "is_staff",
        "is_superuser",
        "groups",
        "user_permissions",
        "last_login",
        "date_joined",
    )

    def has_add_permission(self, request):
        return False


@admin.register(Category, site=admin_site)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("id", "name", "created_at", "updated_at")
    search_fields = ("name",)
    ordering = ("name",)
    readonly_fields = ("created_at", "updated_at")


@admin.register(FoodItem, site=admin_site)
class FoodItemAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "name",
        "category",
        "price",
        "is_available",
        "created_at",
        "image_preview",
    )
    list_filter = ("category", "is_available")
    search_fields = ("name", "description")
    ordering = ("name",)
    list_editable = ("is_available",)
    list_select_related = ("category",)
    readonly_fields = ("created_at", "updated_at", "image_preview")

    @admin.display(description="Image preview")
    def image_preview(self, obj):
        if not obj.image:
            return "No image"
        return format_html(
            '<img src="{}" alt="" style="max-height: 80px; max-width: 120px;">',
            obj.image.url,
        )


@admin.register(RestaurantTable, site=admin_site)
class RestaurantTableAdmin(admin.ModelAdmin):
    list_display = ("id", "table_number", "seating_capacity", "status")
    list_filter = ("status", "seating_capacity")
    search_fields = ("table_number",)
    ordering = ("table_number",)
    readonly_fields = ("created_at", "updated_at")


class CartItemInline(admin.TabularInline):
    model = CartItem
    extra = 0
    can_delete = False
    fields = ("food", "quantity", "item_subtotal", "created_at", "updated_at")
    readonly_fields = fields

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(Cart, site=admin_site)
class CartAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "user",
        "total_items",
        "subtotal",
        "total",
        "created_at",
        "updated_at",
    )
    search_fields = ("user__email",)
    ordering = ("id",)
    readonly_fields = (
        "user",
        "total_items",
        "subtotal",
        "total",
        "created_at",
        "updated_at",
    )
    list_select_related = ("user",)
    inlines = (CartItemInline,)

    def get_queryset(self, request):
        return super().get_queryset(request).prefetch_related("items__food")


@admin.register(CartItem, site=admin_site)
class CartItemAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "cart",
        "customer_email",
        "food",
        "quantity",
        "unit_price",
        "item_subtotal",
        "created_at",
    )
    list_filter = ("created_at",)
    search_fields = ("food__name", "cart__user__email")
    ordering = ("id",)
    readonly_fields = (
        "cart",
        "food",
        "quantity",
        "unit_price",
        "item_subtotal",
        "created_at",
        "updated_at",
    )
    list_select_related = ("cart__user", "food")

    @admin.display(description="Customer", ordering="cart__user__email")
    def customer_email(self, item):
        return item.cart.user.email


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0
    can_delete = False
    fields = (
        "food_name",
        "quantity",
        "unit_price",
        "item_subtotal",
        "created_at",
    )
    readonly_fields = fields

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(Order, site=admin_site)
class OrderAdmin(admin.ModelAdmin):
    list_display = (
        "order_number",
        "customer_name",
        "table_number",
        "status",
        "total_amount",
        "created_at",
    )
    list_filter = ("status", "created_at")
    search_fields = (
        "order_number",
        "customer__email",
        "customer__first_name",
        "customer__last_name",
        "table__table_number",
    )
    ordering = ("-created_at", "-id")
    list_editable = ("status",)
    readonly_fields = (
        "order_number",
        "customer",
        "table",
        "subtotal",
        "total_amount",
        "created_at",
        "updated_at",
    )
    list_select_related = ("customer", "table")
    inlines = (OrderItemInline,)

    @admin.display(description="Customer name", ordering="customer__first_name")
    def customer_name(self, order):
        return order.customer.get_full_name().strip() or order.customer.email

    @admin.display(description="Table number", ordering="table__table_number")
    def table_number(self, order):
        return order.table.table_number if order.table_id else "—"

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(OrderItem, site=admin_site)
class OrderItemAdmin(admin.ModelAdmin):
    list_display = (
        "order",
        "food_name",
        "quantity",
        "unit_price",
        "item_subtotal",
        "created_at",
    )
    list_filter = ("created_at",)
    search_fields = (
        "order__order_number",
        "food_name",
        "order__customer__email",
    )
    ordering = ("-created_at",)
    readonly_fields = (
        "order",
        "food",
        "food_name",
        "quantity",
        "unit_price",
        "item_subtotal",
        "created_at",
    )
    list_select_related = ("order", "order__customer", "food")

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Bill, site=admin_site)
class BillAdmin(admin.ModelAdmin):
    list_display = (
        "bill_number",
        "order",
        "customer",
        "total_amount",
        "created_at",
    )
    list_filter = ("created_at",)
    search_fields = ("bill_number", "order__order_number", "customer__email")
    readonly_fields = (
        "bill_number",
        "order",
        "customer",
        "subtotal",
        "tax_amount",
        "discount_amount",
        "delivery_charge",
        "total_amount",
        "created_at",
        "updated_at",
    )
    list_select_related = ("order", "customer")

    def has_add_permission(self, request):
        return False


@admin.register(Payment, site=admin_site)
class PaymentAdmin(admin.ModelAdmin):
    list_display = (
        "payment_reference",
        "order",
        "customer",
        "payment_method",
        "amount",
        "status",
        "paid_at",
    )
    list_filter = ("payment_method", "status", "created_at")
    search_fields = (
        "payment_reference",
        "transaction_id",
        "order__order_number",
        "bill__bill_number",
        "customer__email",
    )
    readonly_fields = (
        "payment_reference",
        "order",
        "bill",
        "customer",
        "payment_method",
        "amount",
        "status",
        "transaction_id",
        "paid_at",
        "created_at",
        "updated_at",
    )
    list_select_related = ("order", "bill", "customer")

    def has_add_permission(self, request):
        return False
