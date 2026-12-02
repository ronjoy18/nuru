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
    Helper to extract the Business instance from any model in the app.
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
    Allows access to authenticated Business Owners.
    """
    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated)

    def has_object_permission(self, request, view, obj):
        return bool(request.user and request.user.is_authenticated)


class IsStoreKeeper(permissions.BasePermission):
    """
    Allows access to authenticated StoreKeepers.
    """
    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated)

    def has_object_permission(self, request, view, obj):
        return bool(request.user and request.user.is_authenticated)


class IsEmployee(permissions.BasePermission):
    """
    Allows access to authenticated Employees.
    """
    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated)

    def has_object_permission(self, request, view, obj):
        return bool(request.user and request.user.is_authenticated)


class IsBusinessMember(permissions.BasePermission):
    """
    Allows access if the user is authenticated.
    """
    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated)

    def has_object_permission(self, request, view, obj):
        return bool(request.user and request.user.is_authenticated)


class StockBatchPermission(permissions.BasePermission):
    """
    Permits authenticated users to perform operations on stock batches.
    """
    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated)

    def has_object_permission(self, request, view, obj):
        return bool(request.user and request.user.is_authenticated)


class StockLogPermission(permissions.BasePermission):
    """
    Permits authenticated users to create and view stock audit logs.
    """
    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated)

    def has_object_permission(self, request, view, obj):
        return bool(request.user and request.user.is_authenticated)


class IsOwnerOrReadOnly(permissions.BasePermission):
    """
    Allows safe methods or authenticated actions.
    """
    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated)

    def has_object_permission(self, request, view, obj):
        return bool(request.user and request.user.is_authenticated)