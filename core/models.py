import uuid
from decimal import Decimal
from django.db import models
from django.utils import timezone
from django.utils.translation import gettext_lazy as _
from django.contrib.auth.models import AbstractUser
from django.core.validators import MinValueValidator
from phonenumber_field.modelfields import PhoneNumberField


class User(AbstractUser):
    class Role(models.TextChoices):
        ADMIN = "ADMIN", _("Nuru system admin")
        OWNER = "OWNER", _("Business Owner")
        STOREKEEPER = "STOREKEEPER", _("Store Keeper")
        EMPLOYEE = "EMPLOYEE", _("Employee")

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    phone = PhoneNumberField(unique=True, help_text="Enter phone number", blank=True, null=True)
    #id_number = models.CharField(max_length=50, unique=True, blank=True, null=True, help_text="Official ID / Passport Number")
    date_birth = models.DateField(blank=True, null=True, help_text="Date of Birth")
    role = models.CharField(max_length=32, choices=Role.choices, default=Role.OWNER)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        name = self.get_full_name() or self.username
        return f"{name} ({self.get_role_display()}) - {self.phone or 'No Phone'}"


class Business(models.Model):
    class SubscriptionPlan(models.TextChoices):
        FREE_TRIAL = "TRIAL", "14-Day Free Trial"
        STARTER = "STARTER", "Starter Plan (1 Shop)"
        PRO = "PRO", "Pro Anti-Theft (Multi-Shop + ML)"
        ENTERPRISE = "ENTERPRISE", "Enterprise / Diaspora"

    class SubscriptionStatus(models.TextChoices):
        ACTIVE = "ACTIVE", "Active"
        GRACE_PERIOD = "GRACE", "Grace Period (Payment Due)"
        SUSPENDED = "SUSPENDED", "Suspended (Non-Payment)"
        DEACTIVATED = "DEACTIVATED", "Deactivated"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    owner = models.ForeignKey("OwnerProfile", on_delete=models.CASCADE, related_name="businesses")
    name = models.CharField(max_length=255)
    location = models.CharField(max_length=255, blank=True)
    default_currency = models.CharField(max_length=10, default="KES")
    subscription_plan = models.CharField(
        max_length=20,
        choices=SubscriptionPlan.choices,
        default=SubscriptionPlan.FREE_TRIAL,
    )
    subscription_status = models.CharField(
        max_length=20,
        choices=SubscriptionStatus.choices,
        default=SubscriptionStatus.ACTIVE,
    )
    subscription_expires_at = models.DateTimeField(null=True, blank=True)
    is_active = models.BooleanField(default=True)
    deactivation_reason = models.TextField(blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.name} ({self.owner.user.username})"


class OwnerProfile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="owner_profile")
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Owner: {self.user.get_full_name() or self.user.username}"


class StoreKeeperProfile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="storekeeper_profile")
    business = models.ForeignKey(Business, on_delete=models.CASCADE, related_name="storekeepers")
    hired_by = models.ForeignKey(OwnerProfile, on_delete=models.SET_NULL, null=True, related_name="hired_storekeepers")
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Storekeeper: {self.user.username} @ {self.business.name}"


class EmployeeProfile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="employee_profile")
    business = models.ForeignKey(Business, on_delete=models.CASCADE, related_name="employees")
    hired_by = models.ForeignKey(OwnerProfile, on_delete=models.SET_NULL, null=True, related_name="hired_employees")
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Employee: {self.user.username} @ {self.business.name}"


class Product(models.Model):
    class Unit(models.TextChoices):
        KG = "KG", _("Kilograms (kg)")
        GRAM = "G", _("Grams (g)")
        LITER = "L", _("Liters (L)")
        ML = "ML", _("Milliliters (ml)")
        PIECE = "PCS", _("Pieces / Units")
        CRATE = "CRATE", _("Crates")
        SACK = "SACK", _("Sacks / Bags")
        PACKET = "PKT", _("Packets")

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    business = models.ForeignKey(Business, on_delete=models.CASCADE, related_name="products")
    name = models.CharField(max_length=255)
    default_unit = models.CharField(max_length=16, choices=Unit.choices, default=Unit.KG)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("business", "name")

    def __str__(self):
        return f"{self.name} ({self.get_default_unit_display()})"


class StockBatch(models.Model):
    class Status(models.TextChoices):
        PENDING_CONFIRMATION = "PENDING", _("Pending Staff Confirmation")
        DISCREPANCY = "DISCREPANCY", _("Discrepancy Flagged (Mismatch)")
        ACTIVE = "ACTIVE", _("Confirmed & Active")
        CLOSED = "CLOSED", _("Closed / Reconciled")

    class Currency(models.TextChoices):
        KES = "KES", _("KSh (Kenyan Shilling)")
        USD = "USD", _("USD ($)")
        UGX = "UGX", _("UGX")
        TZS = "TZS", _("TZS")

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    business = models.ForeignKey(Business, on_delete=models.CASCADE, related_name="stock_batches")
    product = models.ForeignKey(Product, on_delete=models.PROTECT, related_name="batches")
    unit = models.CharField(max_length=16, choices=Product.Unit.choices, default=Product.Unit.KG)
    currency = models.CharField(max_length=10, choices=Currency.choices, default=Currency.KES)

    owner_incoming_qty = models.DecimalField(
        max_digits=12, decimal_places=3, validators=[MinValueValidator(Decimal("0.001"))]
    )
    total_buying_price = models.DecimalField(
        max_digits=12, decimal_places=2, validators=[MinValueValidator(Decimal("0.00"))]
    )
    selling_price_per_unit = models.DecimalField(
        max_digits=12, decimal_places=2, validators=[MinValueValidator(Decimal("0.01"))]
    )

    staff_confirmed_qty = models.DecimalField(max_digits=12, decimal_places=3, null=True, blank=True)
    confirmed_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name="confirmed_batches")
    confirmed_at = models.DateTimeField(null=True, blank=True)

    remaining_qty = models.DecimalField(max_digits=12, decimal_places=3, null=True, blank=True, validators=[MinValueValidator(Decimal("0.000"))])
    actual_cash_collected = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True, validators=[MinValueValidator(Decimal("0.00"))])

    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING_CONFIRMATION)
    created_at = models.DateTimeField(auto_now_add=True)
    closed_at = models.DateTimeField(null=True, blank=True)

    @property
    def buying_price_per_unit(self) -> Decimal:
        if self.owner_incoming_qty > 0:
            return round(self.total_buying_price / self.owner_incoming_qty, 2)
        return Decimal("0.00")

    @property
    def total_losses_qty(self) -> Decimal:
        total = self.logs.filter(log_type=StockLog.Type.REJECTS).aggregate(total=models.Sum("quantity"))["total"]
        return total or Decimal("0.000")

    @property
    def total_sold_qty(self) -> Decimal:
        if self.remaining_qty is None:
            return Decimal("0.000")
        sold = self.owner_incoming_qty - self.total_losses_qty - self.remaining_qty
        return max(sold, Decimal("0.000"))

    @property
    def expected_revenue(self) -> Decimal:
        return round(self.total_sold_qty * self.selling_price_per_unit, 2)

    @property
    def expected_profit(self) -> Decimal:
        return round(self.expected_revenue - self.total_buying_price, 2)

    @property
    def cash_variance(self) -> Decimal | None:
        if self.actual_cash_collected is None:
            return None
        return round(self.actual_cash_collected - self.expected_revenue, 2)

    def save(self, *args, **kwargs):
        if self.staff_confirmed_qty is not None and self.status != self.Status.CLOSED:
            if self.staff_confirmed_qty != self.owner_incoming_qty:
                self.status = self.Status.DISCREPANCY
            else:
                self.status = self.Status.ACTIVE
        super().save(*args, **kwargs)


class StockLog(models.Model):
    class Type(models.TextChoices):
        INCOMING = "INCOMING", _("Incoming")
        REMAINDER = "REMAINDER", _("Remainder")
        OUTGOING = "OUTGOING", _("Outgoing / Sold")
        REJECTS = "REJECTS", _("Losses / Expired / Crushed")

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    batch = models.ForeignKey(StockBatch, on_delete=models.CASCADE, related_name="logs")
    log_type = models.CharField(max_length=20, choices=Type.choices)
    quantity = models.DecimalField(max_digits=12, decimal_places=3, validators=[MinValueValidator(Decimal("0.001"))])
    reason = models.TextField(blank=True)
    recorded_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, related_name="stock_logs")
    created_at = models.DateTimeField(auto_now_add=True)
    logged_by = models.CharField(max_length=256, choices=User.Role.choices)


class Finances(models.Model):
    class State(models.TextChoices):
        PROFIT = "PROFIT", _("Profit")
        LOSS = "LOSS", _("Loss")
        ALARM = "ALARM", _("Alarm (Discrepancy / Theft Detected)")

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    business = models.ForeignKey(Business, on_delete=models.CASCADE, related_name="financial_reports")
    batch = models.OneToOneField(StockBatch, on_delete=models.CASCADE, null=True, blank=True, related_name="finance_record")
    period_start = models.DateField(default=timezone.now)
    period_end = models.DateField(default=timezone.now)
    total_capital_used = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    expected_revenue = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    actual_revenue_collected = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    loss_value = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    net_profit = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    variance = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    state = models.CharField(max_length=20, choices=State.choices, default=State.PROFIT)
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def evaluate_state(self):
        has_stock_mismatch = (self.batch is not None and self.batch.status == StockBatch.Status.DISCREPANCY)
        if self.variance < Decimal("0.00") or has_stock_mismatch:
            self.state = self.State.ALARM
        elif self.net_profit >= Decimal("0.00"):
            self.state = self.State.PROFIT
        else:
            self.state = self.State.LOSS

    def save(self, *args, **kwargs):
        self.evaluate_state()
        super().save(*args, **kwargs)


# M-Pesa Subscription Payment Model
class MpesaTransaction(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    business = models.ForeignKey(Business, on_delete=models.CASCADE, related_name="mpesa_transactions")
    phone_number = models.CharField(max_length=20)
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    checkout_request_id = models.CharField(max_length=100, unique=True)
    merchant_request_id = models.CharField(max_length=100)
    mpesa_receipt_number = models.CharField(max_length=100, blank=True, null=True)
    status = models.CharField(max_length=30, default="PENDING")
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.business.name} - {self.amount} KES ({self.status})"


class InAppNotification(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="notifications")
    title = models.CharField(max_length=255)
    message = models.TextField()
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Notification for {self.user.username}: {self.title}"    