from rest_framework import serializers
from .models import Category, Product, ProductOption, ProductVariant


class CategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = Category
        # SEC-017: Explicit fields — exclude tenant, is_deleted, deleted_at
        fields = ['id', 'name', 'description', 'image', 'parent', 'sort_order',
                  'is_active', 'created_at', 'updated_at']
        read_only_fields = ['id', 'created_at', 'updated_at']


class ProductVariantSerializer(serializers.ModelSerializer):
    class Meta:
        model = ProductVariant
        # SEC-017: Explicit fields
        fields = ['id', 'option', 'name', 'price_adjustment']
        read_only_fields = ['id']


class ProductOptionSerializer(serializers.ModelSerializer):
    variants = ProductVariantSerializer(many=True, read_only=True)

    class Meta:
        model = ProductOption
        # SEC-017: Explicit fields
        fields = ['id', 'product', 'name', 'is_required', 'allow_multiple', 'variants']
        read_only_fields = ['id']


class ProductSerializer(serializers.ModelSerializer):
    options = ProductOptionSerializer(many=True, read_only=True)
    category = CategorySerializer(read_only=True)
    category_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)

    class Meta:
        model = Product
        # SEC-017: Explicit fields — exclude tenant, is_deleted, deleted_at
        fields = ['id', 'category', 'category_id', 'name', 'description', 'base_price',
                  'image', 'is_active', 'is_recommended', 'options', 'created_at', 'updated_at']
        read_only_fields = ['id', 'created_at', 'updated_at']
