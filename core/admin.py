from django.contrib import admin

# Register your models here.
from datetime import timedelta
from django.contrib import admin, messages
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.utils import timezone
from django.utils.html import format_html

from .models import (
    User,
    Business,
    OwnerProfile,
    StoreKeeperProfile,
    EmployeeProfile,
    Product,
    StockBatch,
    StockLog,
    Finances,
)

# =================================================================
# GLOBAL ADMIN PORTAL BRANDING
# =================================================================
admin.site.site_header = "Nuru Business Solutions — Super Admin Portal"
admin.site.site_title = "Nuru Company Administration"
admin.site.index_title = "Businesses, Subscriptions & Anti-Theft Governance"


# =================================================================
# INLINE VIEWS (View Staff & Products Directly Inside a Business)
# =================================================================
class StoreKeeperInline(admin.TabularInline):
    model = StoreKeeperProfile
    extra = 0
    fields = ("user", "hired_by")
    readonly_fields = ("user", "hired_by")
    can_delete = True


class EmployeeInline(admin.TabularInline):
    model = EmployeeProfile
    extra = 0
    fields = ("user", "hired_by")
    readonly_fields = ("user", "hired_by")
    can_delete = True


class ProductInline(admin.TabularInline):
    model = Product
    extra = 0
    fields = ("name", "default_unit")


# =================================================================
# 1. USER MANAGEMENT (Deactivate/Activate Accounts & Roles)
# =================================================================
@admin.register(User)
class CustomUserAdmin(BaseUserAdmin):
    list_display = (
        "username",
        "email",
        "role",
        "is_active",
        "is_staff",
        "date_joined",
        "last_login",
    )
    list_filter = ("role", "is_active", "is_staff", "date_joined")
    search_fields = ("username", "email", "first_name", "last_name")
    ordering = ("-date_joined",)
    actions = ["activate_users", "deactivate_users"]

    fieldsets = BaseUserAdmin.fieldsets + (
        ("Nuru Role Assignment", {"fields": ("role",)}),
    )

    @admin.action(description="Activate selected user accounts")
    def activate_users(self, request, queryset):
        updated = queryset.update(is_active=True)
        self.message_user(request, f"{updated} user account(s) activated.", messages.SUCCESS)

    @admin.action(description="Deactivate / Lock selected user accounts")
    def deactivate_users(self, request, queryset):
        # Prevent superusers from locking themselves out
        safe_qs = queryset.filter(is_superuser=False)
        updated = safe_qs.update(is_active=False)
        self.message_user(request, f"{updated} user account(s) deactivated.", messages.WARNING)


# =================================================================
# 2. BUSINESSES & SUBSCRIPTIONS ADMINISTRATION
# =================================================================
@admin.register(Business)
class BusinessAdmin(admin.ModelAdmin):
    list_display = (
        "name",
        "owner",
        "subscription_plan",
        "colored_subscription_status",
        "subscription_expires_at",
        "is_active",
        "staff_count",
        "created_at",
    )
    list_filter = (
        "subscription_plan",
        "subscription_status",
        "is_active",
        "created_at",
    )
    search_fields = ("name", "owner__user__username", "owner__user__email")
    list_editable = ("subscription_plan",)
    readonly_fields = ("created_at",)
    inlines = [StoreKeeperInline, EmployeeInline, ProductInline]

    fieldsets = (
        ("Business Identity", {
            "fields": ("name", "owner", "created_at")
        }),
        ("Subscription & Billing Control", {
            "fields": (
                "subscription_plan",
                "subscription_status",
                "subscription_expires_at",
            )
        }),
        ("Account Status & Compliance", {
            "fields": ("is_active", "deactivation_reason")
        }),
    )

    actions = [
        "activate_and_renew_30_days",
        "renew_subscription_365_days",
        "upgrade_to_pro_plan",
        "set_grace_period",
        "suspend_for_non_payment",
        "deactivate_business_and_staff",
    ]

    @admin.display(description="Subscription Status")
    def colored_subscription_status(self, obj):
        colors = {
            "ACTIVE": "#2e7d32",       # Green
            "GRACE": "#ed6c02",        # Orange
            "SUSPENDED": "#DC143C",    # Crimson Red
            "DEACTIVATED": "#741A2F",  # Bridal Red
        }
        color = colors.get(obj.subscription_status, "#2b2b2b")
        return format_html(
            '<span style="color: {}; font-weight: 700;">{}</span>',
            color,
            obj.get_subscription_status_display(),
        )

    @admin.display(description="Total Staff")
    def staff_count(self, obj):
        sk_count = obj.storekeeperprofile_set.count() if hasattr(obj, "storekeeperprofile_set") else 0
        emp_count = obj.employeeprofile_set.count() if hasattr(obj, "employeeprofile_set") else 0
        return f"{sk_count} SK / {emp_count} Emp"

    @admin.action(description="Activate Business & Extend Subscription (+30 Days)")
    def activate_and_renew_30_days(self, request, queryset):
        now = timezone.now()
        for biz in queryset:
            base_date = biz.subscription_expires_at if (biz.subscription_expires_at and biz.subscription_expires_at > now) else now
            biz.subscription_expires_at = base_date + timedelta(days=30)
            biz.subscription_status = Business.SubscriptionStatus.ACTIVE
            biz.is_active = True
            biz.deactivation_reason = ""
            biz.save()
        self.message_user(request, f"{queryset.count()} business(es) activated and extended by 30 days.", messages.SUCCESS)

    @admin.action(description="Renew Annual Subscription (+365 Days)")
    def renew_subscription_365_days(self, request, queryset):
        now = timezone.now()
        for biz in queryset:
            base_date = biz.subscription_expires_at if (biz.subscription_expires_at and biz.subscription_expires_at > now) else now
            biz.subscription_expires_at = base_date + timedelta(days=365)
            biz.subscription_status = Business.SubscriptionStatus.ACTIVE
            biz.is_active = True
            biz.save()
        self.message_user(request, f"{queryset.count()} business(es) renewed for 1 year.", messages.SUCCESS)

    @admin.action(description="Upgrade selected businesses to PRO Anti-Theft Plan")
    def upgrade_to_pro_plan(self, request, queryset):
        updated = queryset.update(subscription_plan=Business.SubscriptionPlan.PRO)
        self.message_user(request, f"{updated} business(es) upgraded to PRO.", messages.SUCCESS)

    @admin.action(description="Move to Grace Period (7-Day Payment Warning)")
    def set_grace_period(self, request, queryset):
        updated = queryset.update(
            subscription_status=Business.SubscriptionStatus.GRACE_PERIOD,
            subscription_expires_at=timezone.now() + timedelta(days=7),
        )
        self.message_user(request, f"{updated} business(es) placed in 7-day grace period.", messages.WARNING)

    @admin.action(description="Suspend Business (Overdue Subscription)")
    def suspend_for_non_payment(self, request, queryset):
        updated = queryset.update(
            subscription_status=Business.SubscriptionStatus.SUSPENDED,
            is_active=False,
            deactivation_reason="Suspended automatically due to overdue subscription.",
        )
        self.message_user(request, f"{updated} business(es) suspended.", messages.WARNING)

    @admin.action(description="Deactivate Business & Lock All Associated Staff Logins")
    def deactivate_business_and_staff(self, request, queryset):
        for biz in queryset:
            biz.is_active = False
            biz.subscription_status = Business.SubscriptionStatus.DEACTIVATED
            if not biz.deactivation_reason:
                biz.deactivation_reason = "Deactivated by Nuru Administration."
            biz.save()

            # Lock staff accounts tied to this business
            User.objects.filter(storekeeper_profile__business=biz).update(is_active=False)
            User.objects.filter(employee_profile__business=biz).update(is_active=False)

        self.message_user(
            request,
            f"{queryset.count()} business(es) and their staff accounts have been deactivated.",
            messages.ERROR,
        )


# =================================================================
# 3. PROFILES (Owners, Storekeepers, Employees)
# =================================================================
@admin.register(OwnerProfile)
class OwnerProfileAdmin(admin.ModelAdmin):
    list_display = ("user", "get_email", "get_active_status")
    search_fields = ("user__username", "user__email")

    @admin.display(description="Email")
    def get_email(self, obj):
        return obj.user.email

    @admin.display(boolean=True, description="Account Active")
    def get_active_status(self, obj):
        return obj.user.is_active


@admin.register(StoreKeeperProfile)
class StoreKeeperProfileAdmin(admin.ModelAdmin):
    list_display = ("user", "business", "hired_by")
    list_filter = ("business",)
    search_fields = ("user__username", "business__name", "hired_by__user__username")


@admin.register(EmployeeProfile)
class EmployeeProfileAdmin(admin.ModelAdmin):
    list_display = ("user", "business", "hired_by")
    list_filter = ("business",)
    search_fields = ("user__username", "business__name", "hired_by__user__username")


# =================================================================
# 4. INVENTORY, STOCK BATCHES & AUDIT LOGS
# =================================================================
@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ("name", "business", "default_unit")
    list_filter = ("default_unit", "business")
    search_fields = ("name", "business__name")


@admin.register(StockBatch)
class StockBatchAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "business",
        "product",
        "owner_incoming_qty",
        "staff_confirmed_qty",
        "remaining_qty",
        "status",
        "created_at",
    )
    list_filter = ("status", "business", "created_at")
    search_fields = ("product__name", "business__name")
    readonly_fields = ("created_at", "closed_at")


@admin.register(StockLog)
class StockLogAdmin(admin.ModelAdmin):
    list_display = ("batch", "log_type", "quantity", "reason", "logged_by", "created_at")
    list_filter = ("log_type", "created_at")
    search_fields = ("batch__product__name", "reason", "logged_by__username")
    readonly_fields = ("created_at",)


# =================================================================
# 5. FINANCIAL AUDITS & ANTI-THEFT ALARMS
# =================================================================
@admin.register(Finances)
class FinancesAdmin(admin.ModelAdmin):
    list_display = (
        "business",
        "batch",
        "period_start",
        "period_end",
        "expected_revenue",
        "actual_revenue_collected",
        "variance",
        "colored_alarm_state",
    )
    list_filter = ("state", "business", "period_end")
    search_fields = ("business__name", "batch__product__name")
    readonly_fields = (
        "business",
        "batch",
        "period_start",
        "period_end",
        "total_capital_used",
        "expected_revenue",
        "actual_revenue_collected",
        "loss_value",
        "net_profit",
        "variance",
        "state",
    )

    @admin.display(description="Audit State")
    def colored_alarm_state(self, obj):
        if obj.state == "ALARM":
            return format_html(
                '<span style="background:#DC143C; color:#fff; padding:3px 8px; border-radius:4px; font-weight:700;">THEFT ALARM</span>'
            )
        return format_html(
            '<span style="color:#2e7d32; font-weight:700;">{}</span>',
            obj.get_state_display(),
        )