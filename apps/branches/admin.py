from django.contrib import admin
from .models import Restaurant, Branch, Table, QRCode, Employee

@admin.action(description='Khóa bàn đã chọn')
def lock_tables(modeladmin, request, queryset):
    updated = queryset.update(is_active=False)
    modeladmin.message_user(request, f'Đã khóa {updated} bàn thành công.')

@admin.action(description='Kích hoạt bàn đã chọn')
def activate_tables(modeladmin, request, queryset):
    updated = queryset.update(is_active=True)
    modeladmin.message_user(request, f'Đã kích hoạt {updated} bàn thành công.')

@admin.register(Table)
class TableAdmin(admin.ModelAdmin):
    list_display = ('name', 'branch', 'capacity', 'is_active')
    list_filter = ('is_active', 'branch')
    search_fields = ('name',)
    actions = [lock_tables, activate_tables]

# Optional: register other models for convenience
@admin.register(Restaurant)
class RestaurantAdmin(admin.ModelAdmin):
    list_display = ('name', 'contact_phone', 'contact_email')

@admin.register(Branch)
class BranchAdmin(admin.ModelAdmin):
    list_display = ('name', 'restaurant', 'phone', 'is_active')
    list_filter = ('is_active', 'restaurant')

@admin.register(QRCode)
class QRCodeAdmin(admin.ModelAdmin):
    list_display = ('table', 'code', 'is_active')

@admin.register(Employee)
class EmployeeAdmin(admin.ModelAdmin):
    list_display = ('user', 'branch', 'is_active')
