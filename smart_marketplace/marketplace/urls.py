from django.urls import path, include
from rest_framework.routers import DefaultRouter
from rest_framework_simplejwt.views import TokenRefreshView

from .views import (
    RegisterView, LoginView, LogoutView, MeView,
    CategoryListCreateView,
    ProductViewSet,
    TopProductsView,
    ReviewListCreateView, ReviewDetailView,
    OrderListCreateView, OrderDetailView,
    DailyStatisticsView,
)

router = DefaultRouter()
router.register(r'products', ProductViewSet, basename='product')

urlpatterns = [
    # Auth
    path('register/', RegisterView.as_view(), name='register'),
    path('login/', LoginView.as_view(), name='login'),
    path('logout/', LogoutView.as_view(), name='logout'),
    path('token/refresh/', TokenRefreshView.as_view(), name='token-refresh'),
    path('me/', MeView.as_view(), name='me'),

    # Products (router)
    path('', include(router.urls)),

    # Reviews nested under products
    path('products/<int:product_pk>/review/', ReviewListCreateView.as_view(), name='product-reviews'),
    path('products/<int:product_pk>/review/<int:pk>/', ReviewDetailView.as_view(), name='product-review-detail'),

    # Top products (cached)
    path('top-products/', TopProductsView.as_view(), name='top-products'),

    # Orders
    path('orders/', OrderListCreateView.as_view(), name='orders'),
    path('orders/<int:pk>/', OrderDetailView.as_view(), name='order-detail'),

    # Categories
    path('categories/', CategoryListCreateView.as_view(), name='categories'),

    # Stats (admin)
    path('stats/', DailyStatisticsView.as_view(), name='daily-stats'),
]
