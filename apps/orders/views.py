from rest_framework import viewsets
from .models import Cart, CartItem, Order, OrderItem
from .serializers import CartSerializer, CartItemSerializer, OrderSerializer, OrderItemSerializer
from rest_framework.permissions import IsAuthenticated, AllowAny

class CartViewSet(viewsets.ModelViewSet):
    queryset = Cart.objects.filter(is_deleted=False)
    serializer_class = CartSerializer
    permission_classes = [AllowAny] # Carts can be anonymous (session-based)

    def get_queryset(self):
        # SEC-001/003: Never expose cross-tenant data; return empty when tenant is unknown
        tenant = getattr(self.request, 'tenant', None)
        if not tenant:
            return self.queryset.none()
        qs = self.queryset.filter(tenant=tenant)
        # SEC-003: Anonymous users may only see their own session cart
        if not self.request.user.is_authenticated:
            session_key = self.request.session.session_key
            qs = qs.filter(session_key=session_key) if session_key else qs.none()
        return qs

class CartItemViewSet(viewsets.ModelViewSet):
    queryset = CartItem.objects.filter(is_deleted=False)
    serializer_class = CartItemSerializer
    permission_classes = [AllowAny]

    def get_queryset(self):
        # SEC-001: Never expose cross-tenant data; return empty when tenant is unknown
        tenant = getattr(self.request, 'tenant', None)
        if not tenant:
            return self.queryset.none()
        return self.queryset.filter(tenant=tenant)

class OrderViewSet(viewsets.ModelViewSet):
    queryset = Order.objects.filter(is_deleted=False)
    serializer_class = OrderSerializer
    permission_classes = [AllowAny] # Orders can be created by anonymous users (guest checkout)

    def get_queryset(self):
        # SEC-001: Never expose cross-tenant data; return empty when tenant is unknown
        tenant = getattr(self.request, 'tenant', None)
        if not tenant:
            return self.queryset.none()
        qs = self.queryset.filter(tenant=tenant)
        # SEC-003: Anonymous users may only see orders they created in this session
        if not self.request.user.is_authenticated:
            session_orders = self.request.session.get('my_orders', [])
            qs = qs.filter(id__in=session_orders) if session_orders else qs.none()
        return qs

    def perform_create(self, serializer):
        """SEC-003: Record new order_id in session so anonymous user can retrieve it later."""
        instance = serializer.save()
        if not self.request.user.is_authenticated:
            session_orders = self.request.session.get('my_orders', [])
            session_orders.append(str(instance.id))
            self.request.session['my_orders'] = session_orders
            self.request.session.modified = True

