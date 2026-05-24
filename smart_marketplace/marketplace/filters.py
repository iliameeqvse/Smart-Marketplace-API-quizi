import django_filters
from .models import Product


class ProductFilter(django_filters.FilterSet):
    min_price = django_filters.NumberFilter(field_name='price', lookup_expr='gte')
    max_price = django_filters.NumberFilter(field_name='price', lookup_expr='lte')
    category = django_filters.NumberFilter(field_name='category__id')
    category_name = django_filters.CharFilter(field_name='category__name', lookup_expr='icontains')
    status = django_filters.ChoiceFilter(choices=Product.Status.choices)
    seller = django_filters.NumberFilter(field_name='seller__id')

    class Meta:
        model = Product
        fields = ['min_price', 'max_price', 'category', 'category_name', 'status', 'seller']
