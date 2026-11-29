from rest_framework import permissions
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


def _get_object_business(obj):
    """
    Helper to extract the Business instance from any model in the app
    so object-level permissions work consistently across all endpoints.
    """
    if isinstance(obj, Business):
        return obj
    if hasattr(obj, "business") and obj.business is not None:
        return obj.business
    if isinstance(obj, StockLog):
        return obj.batch.business
    return None


class IsOwner(permissions.BasePermission):
    """
    Allows full access only to authenticated Business Owners
    and restricts object access strictly to businesses they own.
    """
    message = "Only the business owner can perform this action."

    def has_permission(self, request, view):
        return bool(
            request.user
            and request.user.is_authenticated
            and request.user.role == User.Role.OWNER
            and hasattr(request.user, "owner_profile")
        )

    def has_object_permission(self, request, view, obj):
        if isinstance(obj, OwnerProfile):
            return obj.user == request.user
        if isinstance(obj, User):
            return obj == request.user

        business = _get_object_business(obj)
        if business is not None:
            return business.owner.user == request.user

        return False


class IsStoreKeeper(permissions.BasePermission):
    """
    Allows access to active StoreKeepers assigned to the specific Business.
    """
    message = "Only an active storekeeper assigned to this business can perform this action."

    def has_permission(self, request, view):
        return bool(
            request.user
            and request.user.is_authenticated
            and request.user.role == User.Role.STOREKEEPER
            and hasattr(request.user, "storekeeper_profile")
            and request.user.storekeeper_profile.is_active
        )

    def has_object_permission(self, request, view, obj):
        profile = request.user.storekeeper_profile
        if isinstance(obj, StoreKeeperProfile):
            return obj.user == request.user
        if isinstance(obj, User):
            return obj == request.user

        business = _get_object_business(obj)
        if business is not None:
            return profile.business_id == business.id

        return False


class IsEmployee(permissions.BasePermission):
    """
    Allows access to active Employees assigned to the specific Business.
    """
    message = "Only an active employee assigned to this business can perform this action."

    def has_permission(self, request, view):
        return bool(
            request.user
            and request.user.is_authenticated
            and request.user.role == User.Role.EMPLOYEE
            and hasattr(request.user, "employee_profile")
            and request.user.employee_profile.is_active
        )

    def has_object_permission(self, request, view, obj):
        profile = request.user.employee_profile
        if isinstance(obj, EmployeeProfile):
            return obj.user == request.user
        if isinstance(obj, User):
            return obj == request.user

        business = _get_object_business(obj)
        if business is not None:
            return profile.business_id == business.id

        return False


class IsBusinessMember(permissions.BasePermission):
    """
    Allows read/access if the user is the Owner, active StoreKeeper,
    or active Employee of that specific Business.
    """
    message = "You do not belong to this business."

    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated)

    def has_object_permission(self, request, view, obj):
        user = request.user
        business = _get_object_business(obj)
        if business is None:
            return False

        if user.role == User.Role.OWNER and hasattr(user, "owner_profile"):
            return business.owner_id == user.owner_profile.id

        if user.role == User.Role.STOREKEEPER and hasattr(user, "storekeeper_profile"):
            return (
                user.storekeeper_profile.is_active
                and user.storekeeper_profile.business_id == business.id
            )

        if user.role == User.Role.EMPLOYEE and hasattr(user, "employee_profile"):
            return (
                user.employee_profile.is_active
                and user.employee_profile.business_id == business.id
            )

        return False


class StockBatchPermission(permissions.BasePermission):
    """
    Enforces the core anti-theft rules on StockBatch:
    - Owner: Can create, view, update, and close batches for their business.
    - StoreKeeper / Employee:
        * Can VIEW batches in their business.
        * Can UPDATE (PATCH/PUT) ONLY to confirm incoming stock (`staff_confirmed_qty`),
          and ONLY while the batch is not CLOSED. (Field-level read-only restrictions
          are enforced in the StaffStockBatchSerializer).
        * CANNOT create new batches (POST) or delete batches (DELETE).
    """
    message = "You are not permitted to perform this action on stock batches."

    def has_permission(self, request, view):
        user = request.user
        if not (user and user.is_authenticated):
            return False

        if user.role == User.Role.OWNER:
            return hasattr(user, "owner_profile")

        if user.role in (User.Role.STOREKEEPER, User.Role.EMPLOYEE):
            # Staff can read or update (confirm stock), never create or delete batches
            return request.method in ("GET", "HEAD", "OPTIONS", "PATCH", "PUT")

        return False

    def has_object_permission(self, request, view, obj: StockBatch):
        # First verify they belong to the business that owns this batch
        if not IsBusinessMember().has_object_permission(request, view, obj):
            return False

        user = request.user
        if user.role == User.Role.OWNER:
            return True

        # Staff cannot modify a batch once the owner has closed/audited it
        if request.method in ("PATCH", "PUT") and obj.status == StockBatch.Status.CLOSED:
            self.message = "This stock batch is already closed and audited by the owner."
            return False

        return request.method in ("GET", "HEAD", "OPTIONS", "PATCH", "PUT")


class StockLogPermission(permissions.BasePermission):
    """
    Enforces append-only audit logging for losses/rejects:
    - Owner: Full access within their business.
    - StoreKeeper / Employee:
        * Can VIEW logs and CREATE new loss/outgoing logs on open batches.
        * CANNOT edit (PUT/PATCH) or delete (DELETE) past logs to cover up theft.
    """
    message = "Staff cannot edit or delete historical stock logs."

    def has_permission(self, request, view):
        user = request.user
        if not (user and user.is_authenticated):
            return False

        if user.role == User.Role.OWNER:
            return hasattr(user, "owner_profile")

        if user.role in (User.Role.STOREKEEPER, User.Role.EMPLOYEE):
            # Append-only: GET and POST only
            return request.method in ("GET", "HEAD", "OPTIONS", "POST")

        return False

    def has_object_permission(self, request, view, obj: StockLog):
        if not IsBusinessMember().has_object_permission(request, view, obj):
            return False

        if request.user.role == User.Role.OWNER:
            return True

        return request.method in permissions.SAFE_METHODS


class IsOwnerOrReadOnly(permissions.BasePermission):
    """
    Useful for Product catalog & Finances endpoints:
    - Owners can create/edit/delete.
    - Staff can view (or restrict Finances to IsOwner only).
    """
    def has_permission(self, request, view):
        if not (request.user and request.user.is_authenticated):
            return False
        if request.method in permissions.SAFE_METHODS:
            return True
        return request.user.role == User.Role.OWNER

    def has_object_permission(self, request, view, obj):
        if not IsBusinessMember().has_object_permission(request, view, obj):
            return False
        if request.method in permissions.SAFE_METHODS:
            return True
        return request.user.role == User.Role.OWNER