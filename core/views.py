import base64
import json
import requests
from decimal import Decimal
from django.db.models import Q
from django.contrib.auth import authenticate, login, logout
from django.db import transaction
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.conf import settings
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated, AllowAny
from rest_framework.response import Response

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
    MpesaTransaction,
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
            role = data.get("role", "OWNER")

            user_obj = User.objects.filter(Q(username=username) | Q(email=username)).first()
            if not user_obj:
                return JsonResponse({"success": False, "message": "User account not found."}, status=400)

            # Authenticate directly
            user = authenticate(request, username=user_obj.username, password=password)
            if user is not None:
                if not user.is_active:
                    return JsonResponse({"success": False, "message": "Account pending activation."}, status=400)
                
                login(request, user)
                return JsonResponse({"success": True, "message": "Logged in successfully."})
            
            return JsonResponse({"success": False, "message": "Invalid password or credentials."}, status=400)
        except Exception as e:
            return JsonResponse({"success": False, "message": str(e)}, status=400)
    return JsonResponse({"success": False, "message": "Invalid request method."}, status=405)


def api_register_view(request):
    if request.method == "POST":
        try:
            data = json.loads(request.body)
            username = data.get("username")
            email = data.get("email")
            phone = data.get("phone")
            first_name = data.get("first_name", "")
            last_name = data.get("last_name", "")
            #id_number = data.get("id_number", "")
            date_birth = data.get("date_birth", None)
            business_name = data.get("business_name", "")
            password = data.get("password")
            password_confirm = data.get("password_confirm")

            if password != password_confirm:
                return JsonResponse({"success": False, "message": "Passwords do not match."}, status=400)

            if User.objects.filter(username=username).exists() or User.objects.filter(email=email).exists():
                return JsonResponse({"success": False, "message": "Username or Email already registered."}, status=400)

            with transaction.atomic():
                user = User.objects.create_user(
                    username=username,
                    email=email,
                    phone=phone,
                    first_name=first_name,
                    last_name=last_name,
                    #id_number=id_number,
                    date_birth=date_birth or None,
                    password=password,
                    is_active=False,
                    role=User.Role.OWNER
                )
                owner_prof = OwnerProfile.objects.create(user=user)
                if business_name:
                    Business.objects.create(owner=owner_prof, name=business_name)
                
                request.session['reg_otp'] = "654321"
                request.session['reg_email'] = email

            return JsonResponse({"success": True, "message": "Registration successful. Verify your email with the OTP sent."})
        except Exception as e:
            return JsonResponse({"success": False, "message": str(e)}, status=400)
    return JsonResponse({"success": False}, status=405)


#def api_verify_registration_otp_view(request):
 #   if request.method == "POST":
  #      data = json.loads(request.body)
   #     email = data.get("email")
    #    entered_otp = data.get("otp")

     #   stored_otp = request.session.get('reg_otp')
      #  stored_email = request.session.get('reg_email')

       # if stored_otp and stored_otp == entered_otp and stored_email == email:
        #    try:
         #       user = User.objects.get(email=email)
          #      user.is_active = True
           #     user.save()
            #    del request.session['reg_otp']
             #   del request.session['reg_email']
              #  return JsonResponse({"success": True, "message": "Account verified and activated successfully!"})
#            except User.DoesNotExist:
 #               return JsonResponse({"success": False, "message": "User not found."}, status=404)
  #      return JsonResponse({"success": False, "message": "Invalid or expired OTP."}, status=400)
   # return JsonResponse({"success": False}, status=405)


def api_send_otp_view(request):
    if request.method == "POST":
        data = json.loads(request.body)
        email = data.get("email")
        request.session['reset_otp'] = "123456"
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


def initiate_mpesa_stk_push(request):
    if request.method == "POST" and request.user.is_authenticated:
        try:
            data = json.loads(request.body)
            phone = data.get("phone")
            amount = data.get("amount", 1000)
            business_id = data.get("business_id")

            business = get_object_or_404(Business, id=business_id)
            consumer_key = settings.MPESA_CONSUMER_KEY
            consumer_secret = settings.MPESA_CONSUMER_SECRET
            api_URL = settings.MPESA_AUTH_URL

            get_auth = requests.get(api_URL, auth=(consumer_key, consumer_secret))
            access_token = get_auth.json().get('access_token')

            if not access_token:
                return JsonResponse({"success": False, "message": "Failed to connect to M-Pesa Gateway."}, status=400)

            timestamp = timezone.now().strftime('%Y%m%d%H%M%S')
            password_str = f"{settings.MPESA_SHORTCODE}{settings.MPESA_PASSKEY}{timestamp}"
            stk_password = base64.b64encode(password_str.encode()).decode('utf-8')

            headers = {"Authorization": f"Bearer {access_token}"}
            payload = {
                "BusinessShortCode": settings.MPESA_SHORTCODE,
                "Password": stk_password,
                "Timestamp": timestamp,
                "TransactionType": "CustomerPayBillOnline",
                "Amount": str(amount),
                "PartyA": phone,
                "PartyB": settings.MPESA_SHORTCODE,
                "PhoneNumber": phone,
                "CallBackURL": f"{settings.MPESA_CALLBACK_BASE_URL}/api/payments/mpesa/callback/",
                "AccountReference": f"Nuru Subscription {business.name}",
                "TransactionDesc": "Nuru Business Plan Renewal"
            }

            response = requests.post(settings.MPESA_STK_URL, json=payload, headers=headers)
            res_data = response.json()

            if res_data.get("ResponseCode") == "0":
                MpesaTransaction.objects.create(
                    business=business,
                    phone_number=phone,
                    amount=Decimal(str(amount)),
                    checkout_request_id=res_data.get("CheckoutRequestID"),
                    status="PENDING"
                )
                return JsonResponse({"success": True, "message": "STK Push sent successfully."})
            else:
                return JsonResponse({"success": False, "message": res_data.get("errorMessage", "M-Pesa request failed.")}, status=400)
        except Exception as e:
            return JsonResponse({"success": False, "message": str(e)}, status=400)
    return JsonResponse({"success": False, "message": "Unauthorized."}, status=403)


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
        qs = StockBatch.objects.select_related("business", "product")
        if user.role == User.Role.OWNER and hasattr(user, "owner_profile"):
            return qs.filter(business__owner=user.owner_profile)
        elif user.role == User.Role.STOREKEEPER and hasattr(user, "storekeeper_profile"):
            return qs.filter(business_id=user.storekeeper_profile.business_id)
        elif user.role == User.Role.EMPLOYEE and hasattr(user, "employee_profile"):
            return qs.filter(business_id=user.employee_profile.business_id)
        return StockBatch.objects.none()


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