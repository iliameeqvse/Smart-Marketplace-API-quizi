from rest_framework import generics, viewsets, status, filters
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated, AllowAny
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenRefreshView
from django.utils.decorators import method_decorator
from django.views.decorators.cache import cache_page
from django.db.models import Avg, Count
from django_filters.rest_framework import DjangoFilterBackend

from .models import User, Category, Product, Order, Review, DailyStatistics
from .serializers import (
    RegisterSerializer, LoginSerializer, UserSerializer,
    CategorySerializer,
    ProductSerializer, ProductListSerializer,
    ReviewSerializer,
    OrderCreateSerializer, OrderSerializer,
    DailyStatisticsSerializer,
)
from .permissions import IsSeller, IsCustomer, IsOwnerOrReadOnly, IsReviewAuthor
from .filters import ProductFilter
from .tasks import send_order_confirmation_email, update_product_stock_status

CACHE_TTL = 60 * 15  # 15 minutes


# ─── Auth ──────────────────────────────────────────────────────────────────────

class RegisterView(generics.CreateAPIView):
    """POST /api/register/ – Create a new account."""
    serializer_class = RegisterSerializer
    permission_classes = [AllowAny]

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()

        refresh = RefreshToken.for_user(user)
        return Response({
            'user': UserSerializer(user).data,
            'access': str(refresh.access_token),
            'refresh': str(refresh),
        }, status=status.HTTP_201_CREATED)


class LoginView(APIView):
    """POST /api/login/ – Authenticate and receive JWT tokens."""
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.validated_data['user']

        refresh = RefreshToken.for_user(user)
        return Response({
            'user': UserSerializer(user).data,
            'access': str(refresh.access_token),
            'refresh': str(refresh),
        })


class LogoutView(APIView):
    """POST /api/logout/ – Blacklist the refresh token."""
    permission_classes = [IsAuthenticated]

    def post(self, request):
        try:
            refresh_token = request.data['refresh']
            token = RefreshToken(refresh_token)
            token.blacklist()
            return Response({'detail': 'Successfully logged out.'})
        except Exception:
            return Response({'detail': 'Invalid token.'}, status=status.HTTP_400_BAD_REQUEST)


class MeView(generics.RetrieveUpdateAPIView):
    """GET/PATCH /api/me/ – View or update your profile."""
    serializer_class = UserSerializer
    permission_classes = [IsAuthenticated]

    def get_object(self):
        return self.request.user


# ─── Category ──────────────────────────────────────────────────────────────────

class CategoryListCreateView(generics.ListCreateAPIView):
    queryset = Category.objects.all()
    serializer_class = CategorySerializer
    permission_classes = [IsAuthenticated]


# ─── Product ───────────────────────────────────────────────────────────────────

class ProductViewSet(viewsets.ModelViewSet):
    """
    GET    /api/products/        – List all products (cached 15 min)
    POST   /api/products/        – Create product (Sellers only)
    GET    /api/products/{id}/   – Product detail
    PUT    /api/products/{id}/   – Update (owner Seller only)
    DELETE /api/products/{id}/   – Delete (owner Seller only)
    """
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_class = ProductFilter
    search_fields = ['name', 'description', 'category__name']
    ordering_fields = ['price', 'created_at', 'stock']
    ordering = ['-created_at']

    def get_queryset(self):
        return Product.objects.select_related('category', 'seller').prefetch_related('reviews')

    def get_serializer_class(self):
        if self.action == 'list':
            return ProductListSerializer
        return ProductSerializer

    def get_permissions(self):
        if self.action in ['create']:
            return [IsAuthenticated(), IsSeller()]
        if self.action in ['update', 'partial_update', 'destroy']:
            return [IsAuthenticated(), IsSeller(), IsOwnerOrReadOnly()]
        return []  # read-only open

    @method_decorator(cache_page(CACHE_TTL, key_prefix='product_list'))
    def list(self, request, *args, **kwargs):
        return super().list(request, *args, **kwargs)

    def perform_destroy(self, instance):
        instance.delete()


# ─── Top Products ──────────────────────────────────────────────────────────────

class TopProductsView(generics.ListAPIView):
    """GET /api/top-products/ – Highest rated products (cached)."""
    serializer_class = ProductListSerializer
    permission_classes = []

    @method_decorator(cache_page(CACHE_TTL, key_prefix='top_products'))
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)

    def get_queryset(self):
        return (
            Product.objects
            .select_related('category', 'seller')
            .prefetch_related('reviews')
            .annotate(avg_rating=Avg('reviews__rating'), review_count=Count('reviews'))
            .filter(avg_rating__isnull=False)
            .order_by('-avg_rating', '-review_count')[:10]
        )


# ─── Review ────────────────────────────────────────────────────────────────────

class ReviewListCreateView(generics.ListCreateAPIView):
    """
    GET  /api/products/{id}/review/ – List reviews for a product
    POST /api/products/{id}/review/ – Add a review (authenticated users)
    """
    serializer_class = ReviewSerializer

    def get_permissions(self):
        if self.request.method == 'POST':
            return [IsAuthenticated()]
        return []

    def get_queryset(self):
        return Review.objects.filter(
            product_id=self.kwargs['product_pk']
        ).select_related('user')

    def get_serializer_context(self):
        ctx = super().get_serializer_context()
        ctx['product'] = generics.get_object_or_404(Product, pk=self.kwargs['product_pk'])
        return ctx


class ReviewDetailView(generics.RetrieveUpdateDestroyAPIView):
    """GET/PATCH/DELETE /api/products/{product_pk}/review/{pk}/"""
    serializer_class = ReviewSerializer
    permission_classes = [IsAuthenticated, IsReviewAuthor]

    def get_queryset(self):
        return Review.objects.filter(product_id=self.kwargs['product_pk'])

    def get_serializer_context(self):
        ctx = super().get_serializer_context()
        ctx['product'] = generics.get_object_or_404(Product, pk=self.kwargs['product_pk'])
        return ctx


# ─── Order ─────────────────────────────────────────────────────────────────────

class OrderListCreateView(generics.ListCreateAPIView):
    """
    GET  /api/orders/ – List my orders
    POST /api/orders/ – Place a new order (Customers only)
    """
    permission_classes = [IsAuthenticated]

    def get_serializer_class(self):
        if self.request.method == 'POST':
            return OrderCreateSerializer
        return OrderSerializer

    def get_permissions(self):
        if self.request.method == 'POST':
            return [IsAuthenticated(), IsCustomer()]
        return [IsAuthenticated()]

    def get_queryset(self):
        return Order.objects.filter(customer=self.request.user).prefetch_related(
            'items__product'
        )

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data, context={'request': request})
        serializer.is_valid(raise_exception=True)
        order = serializer.save()

        # Fire async tasks
        send_order_confirmation_email.delay(order.id)
        for item in order.items.all():
            update_product_stock_status.delay(item.product_id)

        return Response(
            OrderSerializer(order, context={'request': request}).data,
            status=status.HTTP_201_CREATED
        )


class OrderDetailView(generics.RetrieveUpdateAPIView):
    """GET/PATCH /api/orders/{id}/ – View or update order status."""
    serializer_class = OrderSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return Order.objects.filter(customer=self.request.user).prefetch_related('items__product')


# ─── Statistics ────────────────────────────────────────────────────────────────

class DailyStatisticsView(generics.ListAPIView):
    """GET /api/stats/ – Daily statistics (staff only)."""
    serializer_class = DailyStatisticsSerializer
    permission_classes = [IsAuthenticated]
    queryset = DailyStatistics.objects.all()

    def get_permissions(self):
        return [IsAuthenticated()]

    def get_queryset(self):
        if not self.request.user.is_staff:
            from rest_framework.exceptions import PermissionDenied
            raise PermissionDenied('Admin access required.')
        return DailyStatistics.objects.all()
