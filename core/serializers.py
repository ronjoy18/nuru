from decimal import Decimal
from django.db import transaction
from django.utils import timezone
from rest_framework import serializers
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


# ==============================================================================
# 1. USER & PROFILE SERIALIZERS
# ==============================================================================

class UserSerializer(serializers.ModelSerializer):
    """Lightweight read-only representation of a User for nested display."""
    full_name = serializers.CharField(source="get_full_name", read_only=True)

    class Meta:
        model = User
        fields = ["id", "username", "full_name", "phone", "role", "created_at"]
        read_only_fields = fields


class OwnerProfileSerializer(serializers.ModelSerializer):
    user = UserSerializer(read_only=True)
    businesses_count = serializers.IntegerField(source="businesses.count", read_only=True)

    class Meta:
        model = OwnerProfile
        fields = ["id", "user", "businesses_count", "created_at"]
        read_only_fields = ["id", "user", "businesses_count", "created_at"]


class StaffRegistrationMixin(serializers.Serializer):
    """
    Shared creation fields when an Owner creates a StoreKeeper or Employee account
    alongside their profile in a single atomic request.
    """
    username = serializers.CharField(write_only=True, max_length=150)
    password = serializers.CharField(write_only=True, min_length=8, style={"input_type": "password"})
    first_name = serializers.CharField(write_only=True, required=False, allow_blank=True)
    last_name = serializers.CharField(write_only=True, required=False, allow_blank=True)
    phone = serializers.CharField(write_only=True, required=False, allow_blank=True, allow_null=True)

    def validate_username(self, value):
        if User.objects.filter(username=value).exists():
            raise serializers.ValidationError("A user with this username already exists.")
        return value

    def validate_business(self, business):
        request = self.context.get("request")
        if request and hasattr(request.user, "owner_profile"):
            if business.owner != request.user.owner_profile:
                raise serializers.ValidationError("You can only assign staff to businesses you own.")
        return business


class StoreKeeperProfileSerializer(StaffRegistrationMixin, serializers.ModelSerializer):
    user = UserSerializer(read_only=True)
    business_name = serializers.CharField(source="business.name", read_only=True)

    class Meta:
        model = StoreKeeperProfile
        fields = [
            "id", "user", "business", "business_name", "hired_by", "is_active", "created_at",
            # Write-only registration inputs
            "username", "password", "first_name", "last_name", "phone",
        ]
        read_only_fields = ["id", "user", "hired_by", "created_at"]

    @transaction.atomic
    def create(self, validated_data):
        request = self.context["request"]
        user = User.objects.create_user(
            username=validated_data.pop("username"),
            password=validated_data.pop("password"),
            first_name=validated_data.pop("first_name", ""),
            last_name=validated_data.pop("last_name", ""),
            phone=validated_data.pop("phone", None) or None,
            role=User.Role.STOREKEEPER,
        )
        return StoreKeeperProfile.objects.create(
            user=user,
            hired_by=request.user.owner_profile,
            **validated_data,
        )


class EmployeeProfileSerializer(StaffRegistrationMixin, serializers.ModelSerializer):
    user = UserSerializer(read_only=True)
    business_name = serializers.CharField(source="business.name", read_only=True)

    class Meta:
        model = EmployeeProfile
        fields = [
            "id", "user", "business", "business_name", "hired_by", "is_active", "created_at",
            # Write-only registration inputs
            "username", "password", "first_name", "last_name", "phone",
        ]
        read_only_fields = ["id", "user", "hired_by", "created_at"]

    @transaction.atomic
    def create(self, validated_data):
        request = self.context["request"]
        user = User.objects.create_user(
            username=validated_data.pop("username"),
            password=validated_data.pop("password"),
            first_name=validated_data.pop("first_name", ""),
            last_name=validated_data.pop("last_name", ""),
            phone=validated_data.pop("phone", None) or None,
            role=User.Role.EMPLOYEE,
        )
        return EmployeeProfile.objects.create(
            user=user,
            hired_by=request.user.owner_profile,
            **validated_data,
        )


class BusinessSerializer(serializers.ModelSerializer):
    owner_name = serializers.CharField(source="owner.user.get_full_name", read_only=True)

    class Meta:
        model = Business
        fields = [
            "id", "owner", "owner_name", "name", "location", "default_currency",
            "subscription_plan", "subscription_status", "subscription_expires_at",
            "is_active", "created_at"
        ]
        read_only_fields = [
            "id", "owner", "owner_name", "subscription_plan", 
            "subscription_status", "subscription_expires_at", "is_active", "created_at"
        ]

    def create(self, validated_data):
        request = self.context["request"]
        return Business.objects.create(owner=request.user.owner_profile, **validated_data)


# ==============================================================================
# 2. PRODUCT & ANTI-THEFT STOCK SERIALIZERS
# ==============================================================================

class ProductSerializer(serializers.ModelSerializer):
    class Meta:
        model = Product
        fields = ["id", "business", "name", "default_unit", "created_at"]
        read_only_fields = ["id", "created_at"]

    def validate_business(self, business):
        request = self.context["request"]
        if business.owner != request.user.owner_profile:
            raise serializers.ValidationError("You cannot add products to a business you do not own.")
        return business


class OwnerStockBatchSerializer(serializers.ModelSerializer):
    """
    Full-access serializer for the Business Owner:
    - Creates incoming batches with BP and SP.
    - Enters end-of-week `remaining_qty` and `actual_cash_collected`.
    - Sees all computed profit and theft-variance properties.
    """
    product_name = serializers.CharField(source="product.name", read_only=True)
    buying_price_per_unit = serializers.DecimalField(max_digits=12, decimal_places=2, read_only=True)
    total_losses_qty = serializers.DecimalField(max_digits=12, decimal_places=3, read_only=True)
    total_sold_qty = serializers.DecimalField(max_digits=12, decimal_places=3, read_only=True)
    expected_revenue = serializers.DecimalField(max_digits=12, decimal_places=2, read_only=True)
    max_possible_revenue = serializers.DecimalField(max_digits=12, decimal_places=2, read_only=True)
    expected_profit = serializers.DecimalField(max_digits=12, decimal_places=2, read_only=True)
    cash_variance = serializers.DecimalField(max_digits=12, decimal_places=2, read_only=True)

    class Meta:
        model = StockBatch
        fields = [
            "id", "business", "product", "product_name", "unit", "currency",
            # Owner inputs
            "owner_incoming_qty", "total_buying_price", "selling_price_per_unit",
            # Staff confirmation (read-only for owner so owner doesn't overwrite staff audit)
            "staff_confirmed_qty", "confirmed_by", "confirmed_at",
            # End-of-week accounting inputs
            "remaining_qty", "actual_cash_collected",
            # Computed model @property fields
            "buying_price_per_unit", "total_losses_qty", "total_sold_qty",
            "expected_revenue", "max_possible_revenue", "expected_profit", "cash_variance",
            "status", "created_at", "closed_at",
        ]
        read_only_fields = [
            "id", "staff_confirmed_qty", "confirmed_by", "confirmed_at",
            "status", "created_at", "closed_at",
        ]

    def validate(self, attrs):
        business = attrs.get("business") or getattr(self.instance, "business", None)
        product = attrs.get("product") or getattr(self.instance, "product", None)
        request = self.context["request"]

        if business and business.owner != request.user.owner_profile:
            raise serializers.ValidationError({"business": "You do not own this business."})

        if business and product and product.business_id != business.id:
            raise serializers.ValidationError({"product": "Selected product does not belong to this business."})

        # Ensure remaining_qty cannot exceed incoming stock minus logged losses
        remaining = attrs.get("remaining_qty")
        if remaining is not None and self.instance is not None:
            max_possible_rem = self.instance.owner_incoming_qty - self.instance.total_losses_qty
            if remaining > max_possible_rem:
                raise serializers.ValidationError({
                    "remaining_qty": f"Remaining stock ({remaining}) cannot exceed available stock after losses ({max_possible_rem})."
                })
        return attrs


class StaffStockBatchSerializer(serializers.ModelSerializer):
    """
    Restricted serializer for StoreKeepers and Employees:
    - All Owner fields (incoming qty, buying price, selling price, remaining qty) are strictly READ-ONLY.
    - Staff can ONLY write `staff_confirmed_qty` upon goods arrival.
    """
    product_name = serializers.CharField(source="product.name", read_only=True)
    total_losses_qty = serializers.DecimalField(max_digits=12, decimal_places=3, read_only=True)

    class Meta:
        model = StockBatch
        fields = [
            "id", "business", "product", "product_name", "unit", "currency",
            "owner_incoming_qty", "selling_price_per_unit",
            "staff_confirmed_qty", "confirmed_by", "confirmed_at",
            "total_losses_qty", "status", "created_at",
        ]
        # Notice `total_buying_price` and `expected_profit` are completely hidden from staff,
        # and every owner-entered figure is locked read-only.
        read_only_fields = [
            "id", "business", "product", "product_name", "unit", "currency",
            "owner_incoming_qty", "selling_price_per_unit",
            "confirmed_by", "confirmed_at", "total_losses_qty", "status", "created_at",
        ]

    def validate_staff_confirmed_qty(self, value):
        if value is None or value < Decimal("0.000"):
            raise serializers.ValidationError("Confirmed quantity cannot be negative.")
        if self.instance and self.instance.staff_confirmed_qty is not None:
            raise serializers.ValidationError(
                "Incoming stock has already been confirmed and locked. Contact the owner for corrections."
            )
        return value

    def update(self, instance, validated_data):
        instance.staff_confirmed_qty = validated_data["staff_confirmed_qty"]
        instance.confirmed_by = self.context["request"].user
        instance.confirmed_at = timezone.now()
        # Triggers StockBatch.save() which flips status to ACTIVE or DISCREPANCY
        instance.save()
        return instance


class StockLogSerializer(serializers.ModelSerializer):
    recorded_by_name = serializers.CharField(source="recorded_by.username", read_only=True)

    class Meta:
        model = StockLog
        fields = ["id", "batch", "log_type", "quantity", "reason", "recorded_by", "recorded_by_name", "created_at"]
        read_only_fields = ["id", "recorded_by", "recorded_by_name", "created_at"]

    def validate(self, attrs):
        request = self.context["request"]
        batch = attrs["batch"]
        log_type = attrs["log_type"]
        quantity = attrs["quantity"]

        if batch.status == StockBatch.Status.CLOSED:
            raise serializers.ValidationError({"batch": "Cannot add logs to a closed/audited batch."})

        # Staff may only log REJECTS (losses) or OUTGOING — never INCOMING or REMAINDER
        if request.user.role in (User.Role.STOREKEEPER, User.Role.EMPLOYEE):
            if log_type not in (StockLog.Type.REJECTS, StockLog.Type.OUTGOING):
                raise serializers.ValidationError({
                    "log_type": "Staff can only record Losses (REJECTS) or Outgoing stock."
                })

        if log_type == StockLog.Type.REJECTS and not attrs.get("reason", "").strip():
            raise serializers.ValidationError({
                "reason": "You must provide a reason when recording crushed, expired, or lost goods."
            })

        # Prevent logging more losses/outgoing than total incoming stock
        if (batch.total_losses_qty + quantity) > batch.owner_incoming_qty:
            raise serializers.ValidationError({
                "quantity": "Logged quantity exceeds the total incoming stock for this batch."
            })

        return attrs

    def create(self, validated_data):
        validated_data["recorded_by"] = self.context["request"].user
        return super().create(validated_data)


class FinancesSerializer(serializers.ModelSerializer):
    business_name = serializers.CharField(source="business.name", read_only=True)
    product_name = serializers.CharField(source="batch.product.name", read_only=True)

    class Meta:
        model = Finances
        fields = [
            "id", "business", "business_name", "batch", "product_name",
            "period_start", "period_end",
            "total_capital_used", "expected_revenue", "actual_revenue_collected",
            "loss_value", "net_profit", "variance", "state", "notes", "created_at",
        ]
        read_only_fields = ["id", "state", "created_at"]