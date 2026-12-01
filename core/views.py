from decimal import Decimal
from django.contrib.auth import authenticate, login, logout
from django.db import transaction
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
import json
from .models import (
    Business,
    EmployeeProfile,
    Finances,
    OwnerProfile,
    Product,
    StockBatch,
    StockLog,
    StoreKeeperProfile,
    User,
)
from .permissions import (
    IsBusinessMember,
    IsEmployee,
    IsOwner,
    IsOwnerOrReadOnly,
    IsStoreKeeper,
    StockBatchPermission,
    StockLogPermission,
)
from .serializers import (
    BusinessSerializer,
    EmployeeProfileSerializer,
    FinancesSerializer,
    OwnerProfileSerializer,
    OwnerStockBatchSerializer,
    ProductSerializer,
    StaffStockBatchSerializer,
    StockLogSerializer,
    StoreKeeperProfileSerializer,
    UserSerializer,
)


def logout_view(request):
    logout(request)
    return redirect("auth-page")


def api_login_view(request):
    if request.method == "POST":
        try:
            data = json.loads(request.body)
            username = data.get("username")
            password = data.get("password")
            user = authenticate(request, username=username, password=password)
            if user is not None:
                login(request, user)
                
                # Device Login Detection & Notification Check
                current_user_agent = request.META.get('HTTP_USER_AGENT', 'Unknown Device')
                last_known_ua = request.session.get('last_user_agent')
                
                if last_known_ua and last_known_ua != current_user_agent:
                    # Trigger security alert email: "We have noticed a new login device, was this you?"
                    # send_device_login_alert_email(user, current_user_agent)
                    pass
                request.session['last_user_agent'] = current_user_agent

                return JsonResponse({"success": True, "message": "Logged in successfully."})
            return JsonResponse({"success": False, "message": "Invalid username or password."}, status=400)
        except Exception as e:
            return JsonResponse({"success": False, "message": str(e)}, status=400)
    return JsonResponse({"success": False, "message": "Invalid request method."}, status=405)


def api_send_otp_view(request):
    if request.method == "POST":
        data = json.loads(request.body)
        email = data.get("email")
        request.session['reset_otp'] = "123456"  # Mock OTP for demo
        request.session['reset_email'] = email
        return JsonResponse({"success": True, "message": "OTP sent successfully to your email."})
    return JsonResponse({"success": False}, status=405)


def api_verify_otp_and_reset_view(request):
    if request.method == "POST":
        data = json.loads(request.body)
        entered_otp = data.get("otp")
        new_password = data.get("new_password")
        email = data.get("email")

        stored_otp = request.session.get('reset_otp')
        stored_email = request.session.get('reset_email')

        if stored_otp and stored_otp == entered_otp and stored_email == email:
            try:
                user = User.objects.get(email=email)
                user.set_password(new_password)
                user.save()
                del request.session['reset_otp']
                del request.session['reset_email']
                return JsonResponse({"success": True, "message": "Password reset successfully!"})
            except User.DoesNotExist:
                return JsonResponse({"success": False, "message": "User with this email not found."}, status=404)
        return JsonResponse({"success": False, "message": "Invalid or expired OTP."}, status=400)
    return JsonResponse({"success": False}, status=405)


def auth_view(request):
    return render(request, 'auth.html')

def home_view(request):
    return render(request, 'home_page.html')

def about_us_view(request):
    return render(request, 'about_us.html')

def faq_view(request):
    return render(request, 'FAQ.html')

def contact_us_view(request):
    return render(request, 'contact_us.html')

def terms_of_use_view(request):
    return render(request, 'terms_of_use.html')

def privacy_policy_view(request):
    return render(request, 'privacy_policy.html')

def manage_subscription_view(request):
    return render(request, 'manage_subscription.html')

def dashboard_dispatcher(request):
    if not request.user.is_authenticated:
        return redirect('auth-page')
    if request.user.role == User.Role.OWNER:
        return render(request, 'owner_dashboard.html')
    if request.user.role == User.Role.EMPLOYEE:
        return render(request, 'employee_dashboard.html')
    if request.user.role == User.Role.STOREKEEPER:
        return render(request, 'store_keeper_dashboard.html')
    if request.user.role == User.Role.ADMIN:
        return render(request, 'internal_login.html')
    return redirect('home-page')


class BusinessViewSet(viewsets.ModelViewSet):
    serializer_class = BusinessSerializer
    permission_classes = [IsAuthenticated, IsOwnerOrReadOnly]

    def get_queryset(self):
        user = self.request.user
        qs = Business.objects.select_related("owner__user")
        if user.role == User.Role.OWNER and hasattr(user, "owner_profile"):
            return qs.filter(owner=user.owner_profile)
        elif user.role == User.Role.STOREKEEPER and hasattr(user, "storekeeper_profile"):
            return qs.filter(id=user.storekeeper_profile.business_id)
        elif user.role == User.Role.EMPLOYEE and hasattr(user, "employee_profile"):
            return qs.filter(id=user.employee_profile.business_id)
        return Business.objects.none()


class StoreKeeperManagementViewSet(viewsets.ModelViewSet):
    serializer_class = StoreKeeperProfileSerializer
    permission_classes = [IsAuthenticated, IsOwner]

    def get_queryset(self):
        user = self.request.user
        qs = StoreKeeperProfile.objects.select_related("user", "business", "hired_by__user")
        if hasattr(user, "owner_profile"):
            return qs.filter(hired_by=user.owner_profile)
        return StoreKeeperProfile.objects.none()


class EmployeeManagementViewSet(viewsets.ModelViewSet):
    serializer_class = EmployeeProfileSerializer
    permission_classes = [IsAuthenticated, IsOwner]

    def get_queryset(self):
        user = self.request.user
        qs = EmployeeProfile.objects.select_related("user", "business", "hired_by__user")
        if hasattr(user, "owner_profile"):
            return qs.filter(hired_by=user.owner_profile)
        return EmployeeProfile.objects.none()


class ProductViewSet(viewsets.ModelViewSet):
    serializer_class = ProductSerializer
    permission_classes = [IsAuthenticated, IsOwnerOrReadOnly]

    def get_queryset(self):
        user = self.request.user
        qs = Product.objects.select_related("business__owner__user")
        if user.role == User.Role.OWNER and hasattr(user, "owner_profile"):
            return qs.filter(business__owner=user.owner_profile)
        elif user.role == User.Role.STOREKEEPER and hasattr(user, "storekeeper_profile"):
            return qs.filter(business_id=user.storekeeper_profile.business_id)
        elif user.role == User.Role.EMPLOYEE and hasattr(user, "employee_profile"):
            return qs.filter(business_id=user.employee_profile.business_id)
        return Product.objects.none()


class StockBatchViewSet(viewsets.ModelViewSet):
    permission_classes = [IsAuthenticated, StockBatchPermission]

    def get_serializer_class(self):
        if self.request.user.role == User.Role.OWNER:
            return OwnerStockBatchSerializer
        return StaffStockBatchSerializer

    def get_queryset(self):
        user = self.request.user
        qs = StockBatch.objects.select_related("business", "product", "confirmed_by")
        if user.role == User.Role.OWNER and hasattr(user, "owner_profile"):
            return qs.filter(business__owner=user.owner_profile)
        elif user.role == User.Role.STOREKEEPER and hasattr(user, "storekeeper_profile"):
            return qs.filter(business_id=user.storekeeper_profile.business_id)
        elif user.role == User.Role.EMPLOYEE and hasattr(user, "employee_profile"):
            return qs.filter(business_id=user.employee_profile.business_id)
        return StockBatch.objects.none()

    @action(detail=True, methods=["post"], permission_classes=[IsAuthenticated, IsOwner])
    @transaction.atomic
    def close_and_audit(self, request, pk=None):
        batch = self.get_object()
        if batch.status == StockBatch.Status.CLOSED:
            return Response({"error": "This batch is already closed."}, status=status.HTTP_400_BAD_REQUEST)

        remaining_qty = request.data.get("remaining_qty")
        actual_cash = request.data.get("actual_cash_collected")

        if remaining_qty is None or actual_cash is None:
            return Response(
                {"error": "Both 'remaining_qty' and 'actual_cash_collected' are required to close a batch."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            batch.remaining_qty = Decimal(str(remaining_qty))
            batch.actual_cash_collected = Decimal(str(actual_cash))
        except (ValueError, TypeError):
            return Response({"error": "Invalid decimal format for quantities or cash."}, status=status.HTTP_400_BAD_REQUEST)

        max_rem = batch.owner_incoming_qty - batch.total_losses_qty
        if batch.remaining_qty > max_rem:
            return Response(
                {"error": f"Remaining stock ({batch.remaining_qty}) cannot exceed stock available after losses ({max_rem})."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        batch.status = StockBatch.Status.CLOSED
        batch.closed_at = timezone.now()
        batch.save()

        finance_record, created = Finances.objects.update_or_create(
            batch=batch,
            defaults={
                "business": batch.business,
                "period_start": batch.created_at.date(),
                "period_end": timezone.now().date(),
                "total_capital_used": batch.total_buying_price,
                "expected_revenue": batch.expected_revenue,
                "actual_revenue_collected": batch.actual_cash_collected,
                "loss_value": batch.total_losses_qty * batch.selling_price_per_unit,
                "net_profit": batch.expected_profit,
                "variance": batch.cash_variance,
            },
        )
        finance_record.save()

        serializer = OwnerStockBatchSerializer(batch, context={"request": request})
        return Response({
            "message": "Batch successfully closed and audited.",
            "batch": serializer.data,
            "financial_state": finance_record.get_state_display(),
            "variance": finance_record.variance,
        }, status=status.HTTP_200_OK)


class StockLogViewSet(viewsets.ModelViewSet):
    serializer_class = StockLogSerializer
    permission_classes = [IsAuthenticated, StockLogPermission]

    def get_queryset(self):
        user = self.request.user
        qs = StockLog.objects.select_related("batch__business", "batch__product", "recorded_by")
        if user.role == User.Role.OWNER and hasattr(user, "owner_profile"):
            return qs.filter(batch__business__owner=user.owner_profile)
        elif user.role == User.Role.STOREKEEPER and hasattr(user, "storekeeper_profile"):
            return qs.filter(batch__business_id=user.storekeeper_profile.business_id)
        elif user.role == User.Role.EMPLOYEE and hasattr(user, "employee_profile"):
            return qs.filter(batch__business_id=user.employee_profile.business_id)
        return StockLog.objects.none()


class FinancesViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = FinancesSerializer
    permission_classes = [IsAuthenticated, IsOwner]

    def get_queryset(self):
        user = self.request.user
        qs = Finances.objects.select_related("business", "batch__product")
        if hasattr(user, "owner_profile"):
            return qs.filter(business__owner=user.owner_profile)
        return Finances.objects.none()