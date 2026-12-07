from django.urls import path

from apps.sqlserver import views

urlpatterns = [
    path('', views.sql_dashboard, name='sql_dashboard'),
    path('menu/', views.sql_menu, name='sql_menu'),
    path('menu/search/', views.sql_menu_search, name='sql_menu_search'),
    path('tables/', views.sql_tables, name='sql_tables'),
    path('orders/', views.sql_orders, name='sql_orders'),
    path('staff/', views.sql_staff, name='sql_staff'),
    path('shifts/', views.sql_shifts, name='sql_shifts'),
    path('customers/', views.sql_customers, name='sql_customers'),
    path('qr/', views.sql_qr_landing, name='sql_qr_landing'),
    path('qr/auth/', views.sql_qr_auth, name='sql_qr_auth'),
    path('qr/order/', views.sql_qr_order_submit, name='sql_qr_order_submit'),
]
