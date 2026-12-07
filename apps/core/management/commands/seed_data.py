from django.core.management.base import BaseCommand

from apps.accounts.models import User
from apps.tenants.models import Tenant
from apps.branches.models import Restaurant, Branch
from apps.catalog.models import Category, Product


class Command(BaseCommand):
    help = 'Tạo dữ liệu mẫu cho development (tenants, menu, branches)'

    def add_arguments(self, parser):
        parser.add_argument(
            '--reset',
            action='store_true',
            help='Xóa toàn bộ dữ liệu cũ trước khi seed',
        )
        parser.add_argument(
            '--tenant-only',
            action='store_true',
            help='Chỉ tạo tenant, không tạo menu',
        )

    def handle(self, *args, **options):
        if options['reset']:
            self.stdout.write('Đang xóa dữ liệu cũ...')
            Tenant.objects.all().delete()
            User.objects.filter(phone_number__in=['0987654321', '0123456789']).delete()

        self._seed_tenant1()
        self._seed_tenant2()

        if not options['tenant_only']:
            self._seed_menu()

        self.stdout.write(self.style.SUCCESS('Seed data hoàn tất!'))

    def _seed_tenant1(self):
        """Tạo tenant Haidilao + owner + branch."""
        if Tenant.objects.filter(subdomain='haidilao').exists():
            self.stdout.write('Tenant haidilao đã tồn tại, bỏ qua.')
            return

        user = User.objects.create_user(
            phone_number='0987654321',
            password='password123',
            role='TENANT_OWNER',
        )
        tenant = Tenant.objects.create(
            subdomain='haidilao',
            name='Haidilao Hotpot',
            owner=user,
        )
        restaurant = Restaurant.objects.create(
            tenant=tenant,
            name='Nha hang Haidilao',
        )
        Branch.objects.create(
            tenant=tenant,
            restaurant=restaurant,
            name='Chi nhanh 1',
            address='Quan 1, HCM',
        )
        self.stdout.write(self.style.SUCCESS('  ✓ Tenant haidilao created'))

    def _seed_tenant2(self):
        """Tạo tenant Manwah + owner + branch."""
        if Tenant.objects.filter(subdomain='manwah').exists():
            self.stdout.write('Tenant manwah đã tồn tại, bỏ qua.')
            return

        user2 = User.objects.create_user(
            phone_number='0123456789',
            password='password123',
            role='TENANT_OWNER',
        )
        tenant2 = Tenant.objects.create(
            subdomain='manwah',
            name='Manwah Taiwanese Hotpot',
            owner=user2,
        )
        rest2 = Restaurant.objects.create(
            tenant=tenant2,
            name='Manwah',
        )
        Branch.objects.create(
            tenant=tenant2,
            restaurant=rest2,
            name='Manwah Thái Hà',
            address='123 Thái Hà, Đống Đa, Hà Nội',
            manager=user2,
        )
        self.stdout.write(self.style.SUCCESS('  ✓ Tenant manwah created'))

    def _seed_menu(self):
        """Tạo menu mẫu cho tenant haidilao."""
        tenant = Tenant.objects.filter(subdomain='haidilao').first()
        if not tenant:
            self.stdout.write(self.style.WARNING('  Tenant haidilao không tồn tại, bỏ qua menu.'))
            return

        if Category.objects.filter(tenant=tenant).exists():
            self.stdout.write('Menu haidilao đã tồn tại, bỏ qua.')
            return

        cat1 = Category.objects.create(tenant=tenant, name='Nước lẩu', sort_order=1)
        cat2 = Category.objects.create(tenant=tenant, name='Thịt bò', sort_order=2)
        cat3 = Category.objects.create(tenant=tenant, name='Hải sản', sort_order=3)

        Product.objects.create(tenant=tenant, category=cat1, name='Lẩu Thái Tomyum', base_price=120000, is_recommended=True)
        Product.objects.create(tenant=tenant, category=cat1, name='Lẩu Cà chua', base_price=110000)
        Product.objects.create(tenant=tenant, category=cat2, name='Thịt bò Kobe A5', base_price=299000, is_recommended=True)
        Product.objects.create(tenant=tenant, category=cat2, name='Ba chỉ bò Mỹ', base_price=150000)
        Product.objects.create(tenant=tenant, category=cat3, name='Tôm hùm Alaska', base_price=590000, is_recommended=True)
        Product.objects.create(tenant=tenant, category=cat3, name='Mực ống', base_price=120000)

        self.stdout.write(self.style.SUCCESS('  ✓ Menu haidilao created (3 categories, 6 products)'))
