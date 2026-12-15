
import re
from decimal import Decimal

import phonenumbers
from django import forms
from django.contrib import admin, messages
from django.core.exceptions import ValidationError
from django.db.models import Q
from django.http import HttpResponseRedirect

from django.urls import reverse
from django.utils.html import format_html, format_html_join
from django.utils.text import Truncator
from django.utils import timezone
from django.utils.safestring import mark_safe

from .models import Order, OrderItem


def fmt_dt(value):
    """Local-time 'YYYY-MM-DD HH:MM' (same clock as the order's Created at)."""
    if not value:
        return "-"
    return timezone.localtime(value).strftime("%Y-%m-%d %H:%M")


def money(value):
    """Admin-only price formatting, e.g. 18,000.00 ₺"""
    return f"{(value or Decimal('0')):,.2f} ₺"


def phone_search_digits(term):
    """If `term` is a (complete, valid) Turkish phone number typed in any style
    ("+90 555 123 45 67", "0555 123 45 67", ...), return its 10 national digits
    ("5551234567"), which is a substring of every way such a number is stored
    ("905551234567", "05551234567", "5551234567"). Otherwise None."""
    term = (term or "").strip()
    if not term or not re.fullmatch(r"[+\d\s()\-]+", term):
        return None
    try:
        parsed = phonenumbers.parse(term, "TR")
    except phonenumbers.NumberParseException:
        return None
    if not phonenumbers.is_valid_number(parsed) or phonenumbers.region_code_for_number(parsed) != "TR":
        return None
    return str(parsed.national_number)


class PhoneSearchMixin:
    """Admin search normally splits the text into words and each word must be
    a substring of a field, so "+90 555 123 45 67" never matches the stored
    "905551234567". When the search text is a valid phone number, also search
    for its national digits. Normal text searches are left untouched."""

    def get_search_results(self, request, queryset, search_term):
        national = phone_search_digits(search_term)
        if not national:
            return super().get_search_results(request, queryset, search_term)
        base = self.model._default_manager.all()
        as_typed, _ = super().get_search_results(request, base, search_term)
        as_digits, _ = super().get_search_results(request, base, national)
        # pk__in sub-queries: no duplicate rows from the items/orders joins.
        return queryset.filter(Q(pk__in=as_typed.values("pk")) | Q(pk__in=as_digits.values("pk"))), False



# Status.choices carries the Turkish labels shown to shoppers (Kargoda,
# Teslim Edildi, ...). The admin panel is English-only per store policy,
# so this is a second, admin-only label set for the SAME values — it
# never touches what's stored or what customers see in their order history.
STATUS_LABELS_EN = {
    Order.Status.PENDING: "Pending",
    Order.Status.CONFIRMED: "Confirmed",
    Order.Status.SHIPPED: "Shipped",
    Order.Status.DELIVERED: "Delivered",
    Order.Status.CANCELLED: "Cancelled",
}


class StatusAdminFilter(admin.SimpleListFilter):
    title = "status"
    parameter_name = "status"

    def lookups(self, request, model_admin):
        return list(STATUS_LABELS_EN.items())

    def queryset(self, request, queryset):
        return queryset.filter(status=self.value()) if self.value() else queryset


class OrderItemStatusFilter(StatusAdminFilter):
    """Same status filter, but for the OrderItem list (status lives on the order)."""

    def queryset(self, request, queryset):
        return queryset.filter(order__status=self.value()) if self.value() else queryset


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0

    # Items are display-only here. Deleting a row would remove the item
    # without giving its quantity back to stock (only Order.cancel() does
    # that), and adding one would bypass the stock checks done at checkout.
    # To undo an order, cancel it - that restocks everything.
    can_delete = False
    fields = ("product", "quantity", "unit_price", "line_total_display")
    readonly_fields = ("product", "quantity", "unit_price", "line_total_display")

    def has_add_permission(self, request, obj=None):
        return False

    @admin.display(description="Line total")
    def line_total_display(self, obj):
        return money(obj.line_total) if obj.pk else "-"


class OrderAdminForm(forms.ModelForm):
    """
    Refuses a Cancelled -> active status change up front when the items are
    no longer in stock, so the admin sees a normal form error instead of a
    "saved successfully" banner for a change that was not applied.
    """

    class Meta:
        model = Order
        fields = "__all__"

    def clean(self):
        cleaned = super().clean()
        new_status = cleaned.get("status")
        if (
            self.instance.pk
            and "status" in self.changed_data
            and self.initial.get("status") == Order.Status.CANCELLED
            and new_status
            and new_status != Order.Status.CANCELLED
        ):
            for item in self.instance.items.select_related("product"):
                if item.product.stock_quantity < item.quantity:
                    self.add_error(
                        "status",
                        f"Not enough stock to re-open this order: '{item.product.name}' "
                        f"has only {item.product.stock_quantity} left (needs {item.quantity}).",
                    )
                    break
        return cleaned


@admin.register(Order)
class OrderAdmin(PhoneSearchMixin, admin.ModelAdmin):

    list_display = (
        "id", "customer", "phone", "address_short", "items_summary",
        "total_quantity", "total_display", "status_en", "whatsapp_notified", "created_at",
    )
    list_filter = (StatusAdminFilter, "whatsapp_notified", "created_at")
    search_fields = (
        "id", "user__username", "user__phone", "user__first_name",
        "user__last_name", "user__address", "items__product__name",
    )

    list_select_related = ("user",)
    form = OrderAdminForm

    fieldsets = (
        (None, {"fields": ("user", "status", "whatsapp_notified", "created_at")}),
        ("Customer info", {
            "fields": ("customer_name", "phone", "address", "customer_since", "customer_last_login"),
        }),
        ("Order summary", {"fields": ("total_quantity", "total_display")}),
    )
    readonly_fields = (
        "created_at", "customer_name", "phone", "address", "customer_since",
        "customer_last_login", "total_quantity", "total_display",
    )
    inlines = [OrderItemInline]
    actions = ["cancel_orders", "resend_whatsapp"]

    def get_queryset(self, request):
        # Prefetch items so the Items / Qty / Total columns don't run one
        # query per row.
        return super().get_queryset(request).prefetch_related("items__product")

    @admin.display(description="Customer", ordering="user__first_name")
    def customer(self, obj):
        if not obj.user_id:
            return "-"
        user = obj.user
        url = reverse("admin:accounts_user_change", args=[user.pk])
        return format_html('<a href="{}">{}</a>', url, user.get_full_name() or user.username)

    @admin.display(description="Name")
    def customer_name(self, obj):
        if not obj.user_id:
            return "-"
        return obj.user.get_full_name() or obj.user.username

    @admin.display(description="Phone", ordering="user__phone")
    def phone(self, obj):
        return obj.user.phone if obj.user_id else "-"

    @admin.display(description="Address")
    def address(self, obj):
        # Full address (line breaks kept) - used on the order page.
        if not obj.user_id or not obj.user.address.strip():
            return "-"
        lines = obj.user.address.strip().splitlines()
        return format_html_join(mark_safe("<br>"), "{}", ((line,) for line in lines))

    @admin.display(description="Address", ordering="user__address")
    def address_short(self, obj):
        addr = (obj.user.address or "").strip() if obj.user_id else ""
        if not addr:
            return "-"
        return format_html('<span title="{}">{}</span>', addr, Truncator(addr).chars(35))

    @admin.display(description="Registered")
    def customer_since(self, obj):
        return fmt_dt(obj.user.date_joined) if obj.user_id else "-"

    @admin.display(description="Last login")
    def customer_last_login(self, obj):
        return fmt_dt(obj.user.last_login) if obj.user_id else "-"

    @admin.display(description="Items")
    def items_summary(self, obj):
        if not obj.pk:
            return "-"
        items = list(obj.items.all())
        if not items:
            return "-"
        shown = [(i.product.name, i.quantity) for i in items[:5]]
        html = format_html_join(
            mark_safe("<br>"), '<span style="white-space:nowrap">{} × {}</span>', shown
        )
        if len(items) > 5:
            return format_html("{}<br>+{} more", html, len(items) - 5)
        return html

    @admin.display(description="Total qty")
    def total_quantity(self, obj):
        return sum(i.quantity for i in obj.items.all()) if obj.pk else "-"

    @admin.display(description="Total")
    def total_display(self, obj):
        if not obj.pk:
            return "-"
        return format_html('<span style="white-space:nowrap">{}</span>', money(obj.total))

    def save_model(self, request, obj, form, change):
        # Status changes involving "Cancelled" must go through Order.cancel()
        # / Order.reopen() so stock stays in sync. Those methods only write
        # `status`, so every other field edited in the same submit
        # (whatsapp_notified, user, ...) is saved afterwards with a normal
        # save - previously it was silently dropped.
        status_changed = change and "status" in form.changed_data
        old_status = form.initial.get("status")

        if status_changed and obj.status == Order.Status.CANCELLED:
            obj.status = old_status or Order.Status.PENDING
            obj.cancel()  # restocks, sets obj.status = CANCELLED
        elif status_changed and old_status == Order.Status.CANCELLED:
            # Un-cancelling: stock has to be taken again (or the change refused).
            new_status = obj.status
            try:
                obj.reopen(new_status)
            except ValidationError as exc:
                # Only reachable if stock ran out between form validation and
                # now (race). Keep it cancelled, still save the other fields.
                obj.status = Order.Status.CANCELLED
                request._order_status_refused = True
                messages.error(
                    request,
                    f"Status not changed: {exc.messages[0]} Other changes were saved.",
                )
        super().save_model(request, obj, form, change)

    def response_change(self, request, obj):
        # Don't follow an error with Django's green "changed successfully".
        if getattr(request, "_order_status_refused", False):
            return HttpResponseRedirect(request.get_full_path())
        return super().response_change(request, obj)

    def get_deleted_objects(self, objs, request):
        # Django asks every related model's admin for delete permission before
        # it lets an order be deleted. OrderItemAdmin refuses all deletes (an
        # item must never be removed on its own: that would skip the restock),
        # which made deleting any order - single or via the bulk action -
        # impossible (403). The items of an order are legitimately removed
        # together with it, and delete_model / delete_queryset below restock
        # them first, so that one permission check is waived here. Deleting
        # an item from its own admin pages stays blocked.
        deleted, model_count, perms_needed, protected = super().get_deleted_objects(objs, request)
        perms_needed.difference_update({OrderItem._meta.verbose_name})
        return deleted, model_count, perms_needed, protected

    def delete_model(self, request, obj):
        # Deleting an order that is still holding stock must give it back.
        if obj.status != Order.Status.CANCELLED:
            obj.cancel()
        super().delete_model(request, obj)

    def delete_queryset(self, request, queryset):
        for order in queryset:
            if order.status != Order.Status.CANCELLED:
                order.cancel()
        super().delete_queryset(request, queryset)

    @admin.display(description="Status")
    def status_en(self, obj):
        return STATUS_LABELS_EN.get(obj.status, obj.status)

    def formfield_for_choice_field(self, db_field, request, **kwargs):
        # Swap the dropdown's labels to English when editing an order in
        # admin — the stored value ("shipped", "delivered", ...) is
        # unchanged, so the site's own Turkish get_status_display() is
        # unaffected.
        if db_field.name == "status":
            kwargs["choices"] = list(STATUS_LABELS_EN.items())
        return super().formfield_for_choice_field(db_field, request, **kwargs)

    @admin.action(description="Cancel selected orders (restocks items)")
    def cancel_orders(self, request, queryset):
        for order in queryset:
            order.cancel()

    @admin.action(description="Resend WhatsApp notification")
    def resend_whatsapp(self, request, queryset):
        from .whatsapp import send_order_notification

        sent = 0
        for order in queryset:
            if send_order_notification(order):
                sent += 1
        self.message_user(request, f"WhatsApp notification sent for {sent} of {queryset.count()} order(s).")


@admin.register(OrderItem)

class OrderItemAdmin(PhoneSearchMixin, admin.ModelAdmin):

    """
    Read-only "who bought what, and how much" report — one row per product
    line. Editing is left to the Order page (which keeps stock in sync).
    """

    list_display = (
        "order_ref", "customer", "phone", "address_short", "product", "quantity",
        "unit_price", "line_total_display", "order_status", "order_date",
    )
    list_filter = (OrderItemStatusFilter, "order__created_at", "product__category")
    search_fields = (
        "order__id", "order__user__username", "order__user__phone",
        "order__user__first_name", "order__user__last_name", "order__user__address",
        "product__name", "product__sku",
    )

    date_hierarchy = "order__created_at"

    list_select_related = ("order__user", "product")
    ordering = ("-order__created_at", "-id")

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    @admin.display(description="Order", ordering="order_id")
    def order_ref(self, obj):
        return f"#{obj.order_id}"

    @admin.display(description="Customer", ordering="order__user__username")
    def customer(self, obj):
        user = obj.order.user
        url = reverse("admin:accounts_user_change", args=[user.pk])
        return format_html('<a href="{}">{}</a>', url, user.get_full_name() or user.username)

    @admin.display(description="Address", ordering="order__user__address")
    def address_short(self, obj):
        addr = (obj.order.user.address or "").strip()
        if not addr:
            return "-"
        return format_html('<span title="{}">{}</span>', addr, Truncator(addr).chars(35))

    @admin.display(description="Phone", ordering="order__user__phone")
    def phone(self, obj):
        return obj.order.user.phone

    @admin.display(description="Line total")
    def line_total_display(self, obj):
        return money(obj.line_total)

    @admin.display(description="Status", ordering="order__status")
    def order_status(self, obj):
        return STATUS_LABELS_EN.get(obj.order.status, obj.order.status)

    @admin.display(description="Ordered at", ordering="order__created_at")
    def order_date(self, obj):
        return obj.order.created_at
