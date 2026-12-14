from decimal import Decimal
import phonenumbers
from django.contrib import admin, messages
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django import forms
from django.contrib.auth.forms import UserChangeForm as BaseUserChangeForm
from django.db import transaction
from django.db.models import Count, DecimalField, ExpressionWrapper, F, Max, Q, Sum
from django.urls import reverse
from django.utils.html import format_html, format_html_join
from django.utils.text import Truncator

from apps.cart.models import Cart
from apps.orders.admin import STATUS_LABELS_EN, PhoneSearchMixin, fmt_dt, money

from apps.orders.admin import STATUS_LABELS_EN, money

from apps.orders.models import Order, OrderItem

from apps.cart.models import Cart
from apps.orders.admin import STATUS_LABELS_EN, PhoneSearchMixin, fmt_dt, money
from apps.orders.models import Order, OrderItem

from .forms import _clean_phone_number, stored_phone_candidates
from .models import User
# Cancelled orders are listed everywhere, but never counted in the totals.
COUNTED_STATUSES = [s for s in Order.Status.values if s != Order.Status.CANCELLED]
LINE_TOTAL = ExpressionWrapper(
    F("quantity") * F("unit_price"),
    output_field=DecimalField(max_digits=14, decimal_places=2),
)
class PhoneCleanMixin:
    """
    Makes the admin treat phone numbers exactly like the site does
    (apps/accounts/forms.py): the number is validated with
    _clean_phone_number and stored as E.164 digits ("905551234567"), which
    is the only shape the SMS/WhatsApp login lookup matches. The duplicate
    check looks at every way the same number may already be stored (E.164,
    "0555...", "555..."), so one number can never end up on two accounts.

    A phone that was not edited is left untouched, so accounts with a
    placeholder phone (e.g. "x12") can still be saved for other changes.
    """

    def clean_phone(self):
        phone = self.cleaned_data.get("phone")
        if self.instance.pk and "phone" not in self.changed_data:
            return phone
        try:
            normalized = _clean_phone_number(phone or "")
        except forms.ValidationError:
            raise forms.ValidationError(
                "Enter a valid Turkish phone number (05XX XXX XX XX or +90 5XX XXX XX XX)."
            )
        taken = (
            User.objects.filter(phone__in=stored_phone_candidates(normalized))
            .exclude(pk=self.instance.pk)
            .first()
        )
        if taken:
            raise forms.ValidationError(
                f"This phone number is already used by the account '{taken.username}'."
            )
        return normalized




class PhoneCleanMixin:
    """
    Makes the admin treat phone numbers exactly like the site does
    (apps/accounts/forms.py): the number is validated with
    _clean_phone_number and stored as E.164 digits ("905551234567"), which
    is the only shape the SMS/WhatsApp login lookup matches. The duplicate
    check looks at every way the same number may already be stored (E.164,
    "0555...", "555..."), so one number can never end up on two accounts.

    A phone that was not edited is left untouched, so accounts with a
    placeholder phone (e.g. "x12") can still be saved for other changes.
    """

    def clean_phone(self):
        phone = self.cleaned_data.get("phone")
        if self.instance.pk and "phone" not in self.changed_data:
            return phone
        try:
            normalized = _clean_phone_number(phone or "")
        except forms.ValidationError:
            raise forms.ValidationError(
                "Enter a valid Turkish phone number (05XX XXX XX XX or +90 5XX XXX XX XX)."
            )
        taken = (
            User.objects.filter(phone__in=stored_phone_candidates(normalized))
            .exclude(pk=self.instance.pk)
            .first()
        )
        if taken:
            raise forms.ValidationError(
                f"This phone number is already used by the account '{taken.username}'."
            )
        return normalized



class AdminUserChangeForm(PhoneCleanMixin, BaseUserChangeForm):
    """
    Overrides the on-screen labels for phone/address inside admin and
    normalises/validates the phone number (see PhoneCleanMixin).
    The model's verbose_name ("Telefon"/"Adres") is left as-is because the
    site's own profile page (apps/accounts/forms.py ProfileForm) reads its
    field labels straight from the model, and that page must stay Turkish.
    """
    class Meta(BaseUserChangeForm.Meta):
        model = User
        labels = {"phone": "Phone", "address": "Address"}


class AdminUserAddForm(PhoneCleanMixin, BaseUserAdmin.add_form):
    """The "Add user" form: same phone rules as the change form."""


@admin.register(User)
class UserAdmin(PhoneSearchMixin, BaseUserAdmin):
    form = AdminUserChangeForm
    add_form = AdminUserAddForm
    fieldsets = BaseUserAdmin.fieldsets + (
        ("Store info", {"fields": ("phone", "address")}),
        ("Orders & purchases", {"fields": ("purchases",)}),
    )
    readonly_fields = ("purchases",)
    # No "email" column: customer accounts never have one anymore (phone is
    # the real identity — see apps/accounts/models.py), so the column would
    # always show blank.

    list_display = (
        "username", "phone", "phone_ok", "first_name", "last_name",
        "address_short", "orders_count", "total_qty", "total_spent", "last_order",
        "last_login", "is_active", "is_staff",
    )
    actions = ["activate_users", "deactivate_users"]
    list_filter = BaseUserAdmin.list_filter
    search_fields = ("username", "phone", "first_name", "last_name", "address")
    # The default add form only asks for username + password, which left
    # `phone` blank; the second such user then crashed on the UNIQUE constraint.
    add_fieldsets = (
        (None, {
            "classes": ("wide",),
            "fields": ("username", "phone", "password1", "password2"),
        }),
    )

    def get_queryset(self, request):
        counted = Q(orders__status__in=COUNTED_STATUSES)
        line = ExpressionWrapper(
            F("orders__items__quantity") * F("orders__items__unit_price"),
            output_field=DecimalField(max_digits=14, decimal_places=2),
        )
        return super().get_queryset(request).annotate(
            _orders_count=Count("orders", filter=counted, distinct=True),
            _total_qty=Sum("orders__items__quantity", filter=counted),
            _total_spent=Sum(line, filter=counted),
            _last_order=Max("orders__created_at", filter=counted),
        )

    @admin.display(description="Address", ordering="address")
    def address_short(self, obj):
        addr = (obj.address or "").strip()
        if not addr:
            return "-"
        return format_html('<span title="{}">{}</span>', addr, Truncator(addr).chars(35))

    @admin.display(description="Last order", ordering="_last_order")
    def last_order(self, obj):
        return obj._last_order or "-"

    @admin.display(description="Orders", ordering="_orders_count")
    def orders_count(self, obj):
        return obj._orders_count

    @admin.display(description="Total qty", ordering="_total_qty")
    def total_qty(self, obj):
        return obj._total_qty or 0

    @admin.display(description="Total spent", ordering="_total_spent")
    def total_spent(self, obj):
        return money(obj._total_spent)

    @admin.display(description="Orders & purchases")
    def purchases(self, obj):
        """What this customer has bought, per product and per order."""
        if not obj or not obj.pk:
            return "-"

        per_product = list(
            OrderItem.objects.filter(order__user=obj, order__status__in=COUNTED_STATUSES)
            .values("product_id", "product__name")
            .annotate(qty=Sum("quantity"), spent=Sum(LINE_TOTAL))
            .order_by("-qty", "product__name")
        )
        orders = list(
            Order.objects.filter(user=obj)
            .prefetch_related("items__product")
            .order_by("-created_at")[:20]
        )
        if not per_product and not orders:
            return "No orders yet."

        total_qty = sum(r["qty"] for r in per_product)
        total_spent = sum((r["spent"] for r in per_product), Decimal("0"))
        product_rows = format_html_join(
            "",
            "<tr><td>{}</td><td>{}</td><td>{}</td></tr>",
            ((r["product__name"], r["qty"], money(r["spent"])) for r in per_product),
        )
        order_rows = format_html_join(
            "",
            '<tr><td><a href="{}">#{}</a></td><td>{}</td><td>{}</td><td>{}</td><td>{}</td></tr>',
            (
                (
                    reverse("admin:orders_order_change", args=[o.pk]),
                    o.pk,

                    fmt_dt(o.created_at),

                    STATUS_LABELS_EN.get(o.status, o.status),
                    ", ".join(f"{i.product.name} × {i.quantity}" for i in o.items.all()) or "-",
                    money(o.total),
                )
                for o in orders
            ),
        )
        all_orders_url = reverse("admin:orders_order_changelist") + f"?user__id__exact={obj.pk}"
        return format_html(
            "<p><b>Totals by product</b> (cancelled orders not counted)</p>"
            "<table><thead><tr><th>Product</th><th>Total qty</th><th>Total spent</th></tr></thead>"
            "<tbody>{}</tbody>"
            "<tfoot><tr><th>All products</th><th>{}</th><th>{}</th></tr></tfoot></table>"
            "<p style='margin-top:14px'><b>Recent orders</b> (latest 20) "
            '— <a href="{}">see all</a></p>'
            "<table><thead><tr><th>Order</th><th>Date</th><th>Status</th><th>Items</th><th>Total</th></tr></thead>"
            "<tbody>{}</tbody></table>",
            product_rows, total_qty, money(total_spent), all_orders_url, order_rows,
        )


    # MySQL: Cart.user is nullable, so Django first runs "UPDATE cart SET
    # user_id = NULL" before deleting the cart rows. That violates the DB check
    # constraint cart_must_have_user_or_session and the delete page answers
    # 500. Deleting the user's carts first avoids that UPDATE entirely.
    @transaction.atomic
    def delete_model(self, request, obj):
        Cart.objects.filter(user=obj).delete()
        super().delete_model(request, obj)

    @transaction.atomic
    def delete_queryset(self, request, queryset):
        Cart.objects.filter(user__in=queryset.values("pk")).delete()
        super().delete_queryset(request, queryset)


    @admin.display(boolean=True, description="Geçerli TR telefon")
    def phone_ok(self, obj):
        """False for 'x12' placeholders, foreign or malformed numbers: such
        accounts can never receive the WhatsApp login code."""
        try:
            parsed = phonenumbers.parse((obj.phone or "").strip(), "TR")
        except phonenumbers.NumberParseException:
            return False
        return phonenumbers.is_valid_number(parsed) and phonenumbers.region_code_for_number(parsed) == "TR"

    @admin.action(description="Seçili kullanıcıları aktif et")
    def activate_users(self, request, queryset):
        updated = queryset.update(is_active=True)
        self.message_user(request, f"{updated} kullanıcı aktif edildi.", messages.SUCCESS)

    @admin.action(description="Seçili kullanıcıları pasif et")
    def deactivate_users(self, request, queryset):
        # Never let an admin lock themselves out by accident.
        updated = queryset.exclude(pk=request.user.pk).update(is_active=False)
        self.message_user(request, f"{updated} kullanıcı pasif edildi.", messages.SUCCESS)