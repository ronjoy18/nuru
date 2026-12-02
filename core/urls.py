from django.urls import path, include
from rest_framework.routers import DefaultRouter
from . import views

router = DefaultRouter()
router.register(r"businesses", views.BusinessViewSet, basename="business")
router.register(r"storekeepers", views.StoreKeeperManagementViewSet, basename="storekeeper")
router.register(r"employees", views.EmployeeManagementViewSet, basename="employee")
router.register(r"products", views.ProductViewSet, basename="product")
router.register(r"batches", views.StockBatchViewSet, basename="stockbatch")
router.register(r"logs", views.StockLogViewSet, basename="stocklog")
router.register(r"finances", views.FinancesViewSet, basename="finances")

urlpatterns = [
    path("", views.home_view, name="home-page"),
    path("auth/", views.auth_view, name="auth-page"),
    path("contact/us/", views.contact_us_view, name="contact-us"),
    path("about/us/", views.about_us_view, name="about-us"),
    path("FAQ/", views.faq_view, name="FAQ"),
    path("manage/subscription/", views.manage_subscription_view, name="manage-subscription"),
    path("profile/dashboard/", views.dashboard_dispatcher, name="dashboard"),
    path("logout/", views.logout_view, name="logout"),
    
    path("api/bizz/v2/", include(router.urls)),
    path("privacy-policy/", views.privacy_policy_view, name="privacy-policy"),
    path("terms-of-use/", views.terms_of_use_view, name="terms-of-use"),
    path("api/auth/login/", views.api_login_view, name="api-login"),
    path("api/auth/register/", views.api_register_view, name="api-register"),
    #path("api/auth/verify-registration-otp/", views.api_verify_registration_otp_view, name="api-verify-registration-otp"),
    path("api/auth/send-otp/", views.api_send_otp_view, name="api-send-otp"),
    path("api/auth/reset-password/", views.api_verify_otp_and_reset_view, name="api-reset-password"),
    path("api/payments/mpesa/stk/", views.initiate_mpesa_stk_push, name="mpesa-stk-push"),
]