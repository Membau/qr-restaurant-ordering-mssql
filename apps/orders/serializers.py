from rest_framework import serializers
from .models import Cart, CartItem, Order, OrderItem
from apps.catalog.serializers import ProductSerializer, ProductVariantSerializer


class CartItemSerializer(serializers.ModelSerializer):
    product = ProductSerializer(read_only=True)
    product_id = serializers.UUIDField(write_only=True)
    variant = ProductVariantSerializer(read_only=True)
    variant_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)

    class Meta:
        model = CartItem
        # SEC-017: Explicit fields — exclude tenant, is_deleted, deleted_at
        fields = ['id', 'cart', 'product', 'product_id', 'variant', 'variant_id',
                  'quantity', 'notes']
        read_only_fields = ['id']


class CartSerializer(serializers.ModelSerializer):
    items = CartItemSerializer(many=True, read_only=True)

    class Meta:
        model = Cart
        # SEC-017: Explicit fields — exclude tenant, is_deleted, deleted_at
        fields = ['id', 'session_key', 'user', 'branch', 'table', 'coupon', 'items',
                  'created_at', 'updated_at']
        read_only_fields = ['id', 'created_at', 'updated_at']


class OrderItemSerializer(serializers.ModelSerializer):
    product = ProductSerializer(read_only=True)
    variant = ProductVariantSerializer(read_only=True)

    class Meta:
        model = OrderItem
        # SEC-017: Explicit fields — exclude tenant, is_deleted, deleted_at
        fields = ['id', 'order', 'product', 'variant', 'quantity', 'price', 'notes', 'total_price']
        read_only_fields = ['id', 'price', 'total_price']


class OrderSerializer(serializers.ModelSerializer):
    items = OrderItemSerializer(many=True, read_only=True)

    class Meta:
        model = Order
        # SEC-017: Explicit fields — exclude tenant, is_deleted, deleted_at
        # tenant is intentionally omitted: set server-side from request.tenant
        fields = ['id', 'user', 'branch', 'table', 'status', 'total_amount',
                  'coupon', 'discount_amount', 'final_amount', 'customer_notes',
                  'items', 'created_at', 'updated_at']
        read_only_fields = ['id', 'total_amount', 'discount_amount', 'final_amount',
                            'created_at', 'updated_at']
