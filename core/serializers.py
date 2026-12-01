from decimal import Decimal
from django.db import transaction
from django.utils import timezone
from rest_framework import serializers
from phonenumber_field.serializerfields import PhoneNumberField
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
    MpesaTransaction,
)


class UserSerializer(serializers.ModelSerializer):
    full_name = serializers.CharField(source="get_full_name", read_only=True)
    phone = PhoneNumberField(allow_null=True, required=False)

    class Meta:
        model = User
        fields = ["id", "username", "full_name", "phone", "role", "created_at"]
        read_only_fields = ["id", "created_at"]


class OwnerProfileSerializer(serializers.ModelSerializer):
    user = UserSerializer(read_only=True)
    businesses_count = serializers.IntegerField(source="businesses.count", read_only=True)

    class Meta:
        model = OwnerProfile
        fields = ["id", "user", "businesses_count", "created_at"]
        read_only_fields = ["id", "user", "businesses_count", "created_at"]


class StaffRegistrationMixin(serializers.Serializer):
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

    def validate(self, attrs):
        request = self.context["request"]
        # Ensure one business can only be tied to one user (owner profile)
        if Business.objects.filter(name=attrs.get("name"), owner=request.user.owner_profile).exists():
            raise serializers.ValidationError("You already own a business with this name.")
        return attrs

    def create(self, validated_data):
        request = self.context["request"]
        return Business.objects.create(owner=request.user.owner_profile, **validated_data)


class ProductSerializer(serializers.ModelSerializer):
    class Meta:
        model = Product
        fields = ["id", "business", "name", "default_unit", "created_at"]
        read_only_fields = ["id", "created_at"]


class OwnerStockBatchSerializer(serializers.ModelSerializer):
    product_name = serializers.CharField(source="product.name", read_only=True)
    expected_profit = serializers.DecimalField(max_digits=12, decimal_places=2, read_only=True)

    class Meta:
        model = StockBatch
        fields = [
            "id", "business", "product", "product_name", "unit", "currency",
            "owner_incoming_qty", "total_buying_price", "selling_price_per_unit",
            "staff_confirmed_qty", "remaining_qty", "actual_cash_collected",
            "expected_profit", "status", "created_at", "closed_at",
        ]
        read_only_fields = ["id", "status", "created_at", "closed_at"]


class StaffStockBatchSerializer(serializers.ModelSerializer):
    product_name = serializers.CharField(source="product.name", read_only=True)

    class Meta:
        model = StockBatch
        fields = ["id", "business", "product", "product_name", "unit", "currency", "owner_incoming_qty", "staff_confirmed_qty", "status", "created_at"]
        read_only_fields = ["id", "business", "product", "product_name", "unit", "currency", "owner_incoming_qty", "status", "created_at"]

    def update(self, instance, validated_data):
        instance.staff_confirmed_qty = validated_data["staff_confirmed_qty"]
        instance.confirmed_by = self.context["request"].user
        instance.confirmed_at = timezone.now()
        instance.save()
        return instance


class StockLogSerializer(serializers.ModelSerializer):
    class Meta:
        model = StockLog
        fields = ["id", "batch", "log_type", "quantity", "reason", "recorded_by", "created_at"]
        read_only_fields = ["id", "recorded_by", "created_at"]

    def create(self, validated_data):
        validated_data["recorded_by"] = self.context["request"].user
        return super().create(validated_data)


class FinancesSerializer(serializers.ModelSerializer):
    class Meta:
        model = Finances
        fields = "__all__"