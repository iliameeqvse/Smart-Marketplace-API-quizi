from rest_framework import serializers
from rest_framework_simplejwt.tokens import RefreshToken
from django.contrib.auth import authenticate
from .models import User, Category, Product, Order, OrderItem, Review, DailyStatistics


# ─── Auth ──────────────────────────────────────────────────────────────────────

class RegisterSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, min_length=8)
    password2 = serializers.CharField(write_only=True)

    class Meta:
        model = User
        fields = ['email', 'first_name', 'last_name', 'role', 'password', 'password2']

    def validate(self, attrs):
        if attrs['password'] != attrs.pop('password2'):
            raise serializers.ValidationError({'password': 'Passwords do not match.'})
        return attrs

    def create(self, validated_data):
        return User.objects.create_user(**validated_data)


class LoginSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True)

    def validate(self, attrs):
        user = authenticate(username=attrs['email'], password=attrs['password'])
        if not user:
            raise serializers.ValidationError('Invalid credentials.')
        if not user.is_active:
            raise serializers.ValidationError('Account is disabled.')
        attrs['user'] = user
        return attrs


class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ['id', 'email', 'first_name', 'last_name', 'role', 'is_verified', 'date_joined']
        read_only_fields = ['id', 'is_verified', 'date_joined']


# ─── Category ──────────────────────────────────────────────────────────────────

class CategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = Category
        fields = ['id', 'name', 'description']


# ─── Product ───────────────────────────────────────────────────────────────────

class ProductSerializer(serializers.ModelSerializer):
    seller_email = serializers.EmailField(source='seller.email', read_only=True)
    category_name = serializers.CharField(source='category.name', read_only=True)
    average_rating = serializers.FloatField(read_only=True)

    class Meta:
        model = Product
        fields = [
            'id', 'name', 'description', 'price', 'stock', 'status',
            'category', 'category_name', 'seller', 'seller_email',
            'average_rating', 'created_at',
        ]
        read_only_fields = ['id', 'seller', 'status', 'created_at']

    def create(self, validated_data):
        validated_data['seller'] = self.context['request'].user
        return super().create(validated_data)


class ProductListSerializer(serializers.ModelSerializer):
    """Lightweight serializer for list views."""
    category_name = serializers.CharField(source='category.name', read_only=True)
    average_rating = serializers.FloatField(read_only=True)

    class Meta:
        model = Product
        fields = ['id', 'name', 'price', 'stock', 'status', 'category_name', 'average_rating']


# ─── Review ────────────────────────────────────────────────────────────────────

class ReviewSerializer(serializers.ModelSerializer):
    user_email = serializers.EmailField(source='user.email', read_only=True)

    class Meta:
        model = Review
        fields = ['id', 'product', 'user', 'user_email', 'rating', 'comment', 'created_at']
        read_only_fields = ['id', 'user', 'product', 'created_at']

    def validate(self, attrs):
        request = self.context['request']
        product = self.context['product']
        if self.instance is None:  # creating new
            if Review.objects.filter(product=product, user=request.user).exists():
                raise serializers.ValidationError('You have already reviewed this product.')
        return attrs

    def create(self, validated_data):
        validated_data['user'] = self.context['request'].user
        validated_data['product'] = self.context['product']
        return super().create(validated_data)


# ─── Order ─────────────────────────────────────────────────────────────────────

class OrderItemSerializer(serializers.ModelSerializer):
    product_name = serializers.CharField(source='product.name', read_only=True)
    subtotal = serializers.DecimalField(max_digits=10, decimal_places=2, read_only=True)

    class Meta:
        model = OrderItem
        fields = ['id', 'product', 'product_name', 'quantity', 'price_at_purchase', 'subtotal']
        read_only_fields = ['id', 'price_at_purchase', 'subtotal']


class OrderCreateSerializer(serializers.Serializer):
    """Handles order creation with items."""
    items = serializers.ListField(
        child=serializers.DictField(),
        min_length=1
    )

    def validate_items(self, items):
        validated = []
        for item in items:
            try:
                product_id = int(item.get('product_id'))
                quantity = int(item.get('quantity', 1))
            except (TypeError, ValueError):
                raise serializers.ValidationError('Invalid product_id or quantity.')

            try:
                product = Product.objects.get(id=product_id, status=Product.Status.AVAILABLE)
            except Product.DoesNotExist:
                raise serializers.ValidationError(f'Product {product_id} not found or unavailable.')

            if product.stock < quantity:
                raise serializers.ValidationError(
                    f'Insufficient stock for "{product.name}". Available: {product.stock}.'
                )
            validated.append({'product': product, 'quantity': quantity})
        return validated

    def create(self, validated_data):
        customer = self.context['request'].user
        items = validated_data['items']

        order = Order.objects.create(customer=customer, total_price=0)
        total = 0

        for item in items:
            product = item['product']
            quantity = item['quantity']
            price = product.price

            OrderItem.objects.create(
                order=order,
                product=product,
                quantity=quantity,
                price_at_purchase=price,
            )

            # Reduce stock
            product.stock -= quantity
            product.save()

            total += price * quantity

        order.total_price = total
        order.save()
        return order


class OrderSerializer(serializers.ModelSerializer):
    items = OrderItemSerializer(many=True, read_only=True)
    customer_email = serializers.EmailField(source='customer.email', read_only=True)

    class Meta:
        model = Order
        fields = ['id', 'customer', 'customer_email', 'created_at', 'total_price', 'status', 'items']
        read_only_fields = ['id', 'customer', 'created_at', 'total_price']


# ─── Stats ─────────────────────────────────────────────────────────────────────

class DailyStatisticsSerializer(serializers.ModelSerializer):
    class Meta:
        model = DailyStatistics
        fields = ['date', 'total_orders', 'total_revenue']
