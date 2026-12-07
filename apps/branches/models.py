from django.db import models
from apps.tenants.models import TenantAwareModel
from django.conf import settings

class Restaurant(TenantAwareModel):
    name = models.CharField(max_length=255)
    description = models.TextField(blank=True)
    logo = models.ImageField(upload_to='restaurant_logos/', null=True, blank=True)
    contact_phone = models.CharField(max_length=20, blank=True)
    contact_email = models.EmailField(blank=True)

    def __str__(self):
        return self.name

class Branch(TenantAwareModel):
    restaurant = models.ForeignKey(Restaurant, on_delete=models.CASCADE, related_name='branches')
    name = models.CharField(max_length=255)
    address = models.TextField()
    phone = models.CharField(max_length=20, blank=True)
    is_active = models.BooleanField(default=True)
    manager = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name='managed_branches')

    def __str__(self):
        return f"{self.restaurant.name} - {self.name}"

class Table(TenantAwareModel):
    class Status(models.TextChoices):
        AVAILABLE = 'AVAILABLE', 'Trống'
        OCCUPIED = 'OCCUPIED', 'Đang phục vụ'
        RESERVED = 'RESERVED', 'Đã đặt trước'
        MAINTENANCE = 'MAINTENANCE', 'Bảo trì'

    branch = models.ForeignKey(Branch, on_delete=models.CASCADE, related_name='tables')
    name = models.CharField(max_length=50) # e.g. T1, VIP1
    capacity = models.PositiveIntegerField(default=4)
    status = models.CharField(max_length=15, choices=Status.choices, default=Status.AVAILABLE)
    is_active = models.BooleanField(default=True)
    last_paid_at = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return f"{self.branch.name} - {self.name}"

class QRCode(TenantAwareModel):
    table = models.OneToOneField(Table, on_delete=models.CASCADE, related_name='qr_code')
    code = models.CharField(max_length=255, unique=True)
    image = models.ImageField(upload_to='qrcodes/', null=True, blank=True)
    is_active = models.BooleanField(default=True)

    def __str__(self):
        return f"QR for {self.table}"

class Employee(TenantAwareModel):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='employee_profile')
    branch = models.ForeignKey(Branch, on_delete=models.SET_NULL, null=True, blank=True, related_name='employees')
    supervisor = models.ForeignKey('self', on_delete=models.SET_NULL, null=True, blank=True, related_name='subordinates')
    languages = models.CharField(max_length=255, blank=True, default='Tiếng Việt')
    assigned_tables = models.ManyToManyField(Table, blank=True, related_name='assigned_employees')
    is_active = models.BooleanField(default=True)

    def __str__(self):
        return f"{self.user.phone_number} - {self.branch.name if self.branch else 'All Branches'}"


class WorkShift(TenantAwareModel):
    """Lịch ca làm việc theo chi nhánh (ERD: SHIFT & EMPLOYEE_SHIFT)."""
    branch = models.ForeignKey(Branch, on_delete=models.CASCADE, related_name='work_shifts')
    work_date = models.DateField()
    start_time = models.TimeField()
    end_time = models.TimeField()
    employees = models.ManyToManyField(Employee, blank=True, related_name='work_shifts')

    class Meta:
        ordering = ['-work_date', 'start_time']
        unique_together = ('branch', 'work_date', 'start_time')

    def __str__(self):
        return f"{self.branch.name} - {self.work_date} ({self.start_time:%H:%M}-{self.end_time:%H:%M})"


class ShiftRecord(TenantAwareModel):
    class Status(models.TextChoices):
        OPEN = 'OPEN', 'Đang ca'
        CLOSED = 'CLOSED', 'Đã giao ca'

    branch = models.ForeignKey(Branch, on_delete=models.SET_NULL, null=True, blank=True, related_name='shifts')
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='shifts')
    started_at = models.DateTimeField(auto_now_add=True)
    ended_at = models.DateTimeField(null=True, blank=True)
    handover_note = models.TextField(blank=True, default='')
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.OPEN)

    class Meta:
        ordering = ['-started_at']

    def __str__(self):
        return f"{self.user.phone_number} - {self.get_status_display()} ({self.started_at:%d/%m %H:%M})"
