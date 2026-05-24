from rest_framework.permissions import BasePermission, SAFE_METHODS


class IsSeller(BasePermission):
    """Allow access only to users with the Seller role."""
    message = 'Only sellers can perform this action.'

    def has_permission(self, request, view):
        return request.user.is_authenticated and request.user.is_seller


class IsCustomer(BasePermission):
    """Allow access only to users with the Customer role."""
    message = 'Only customers can perform this action.'

    def has_permission(self, request, view):
        return request.user.is_authenticated and request.user.is_customer


class IsSellerOrReadOnly(BasePermission):
    """Read-only for everyone; write access for sellers only."""

    def has_permission(self, request, view):
        if request.method in SAFE_METHODS:
            return True
        return request.user.is_authenticated and request.user.is_seller


class IsOwnerOrReadOnly(BasePermission):
    """Object-level: owner can edit/delete, others read-only."""

    def has_object_permission(self, request, view, obj):
        if request.method in SAFE_METHODS:
            return True
        return obj.seller == request.user


class IsReviewAuthor(BasePermission):
    """Only the review author can edit or delete."""

    def has_object_permission(self, request, view, obj):
        if request.method in SAFE_METHODS:
            return True
        return obj.user == request.user
