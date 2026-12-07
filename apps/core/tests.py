from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.urls import reverse

from apps.branches.models import Branch, Employee, Restaurant
from apps.tenants.models import Tenant

User = get_user_model()


class LoginRedirectLocalhostTests(TestCase):
    def setUp(self):
        self.host = '127.0.0.1:8000'
        self.login_url = reverse('login')
        self.platform_url = reverse('platform_dashboard')
        self.tenant_admin_url = reverse('admin_dashboard')

        self.super_admin = User.objects.create_user(
            phone_number='0900000001',
            password='password123',
            role=User.Role.SUPER_ADMIN,
        )

        self.owner = User.objects.create_user(
            phone_number='0900000002',
            password='password123',
            role=User.Role.TENANT_OWNER,
        )
        self.tenant = Tenant.objects.create(
            name='Test Restaurant',
            subdomain='testrest',
            owner=self.owner,
            is_active=True,
        )
        self.restaurant = Restaurant.objects.create(
            tenant=self.tenant,
            name='Test Restaurant',
        )
        self.branch = Branch.objects.create(
            tenant=self.tenant,
            restaurant=self.restaurant,
            name='Main Branch',
            address='123 Test St',
        )

        self.staff = User.objects.create_user(
            phone_number='0900000003',
            password='password123',
            role=User.Role.STAFF,
        )
        self.employee = Employee.objects.create(
            tenant=self.tenant,
            user=self.staff,
            branch=self.branch,
            is_active=True,
        )

        self.orphan_user = User.objects.create_user(
            phone_number='0900000004',
            password='password123',
            role=User.Role.CUSTOMER,
        )

    def test_super_admin_revisiting_login_redirects_to_platform_dashboard(self):
        client = Client(HTTP_HOST=self.host)
        client.force_login(self.super_admin)

        response = client.get(self.login_url)
        self.assertRedirects(response, self.platform_url)

    def test_tenant_owner_revisiting_login_without_session_tenant_sets_session_and_loads_dashboard(self):
        client = Client(HTTP_HOST=self.host)
        client.force_login(self.owner)

        response = client.get(self.login_url, follow=True)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.redirect_chain[-1][0], self.tenant_admin_url)
        self.assertEqual(client.session.get('tenant_id'), str(self.tenant.id))

    def test_employee_revisiting_login_without_session_tenant_sets_session_and_loads_dashboard(self):
        client = Client(HTTP_HOST=self.host)
        client.force_login(self.staff)

        response = client.get(self.login_url, follow=True)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.redirect_chain[-1][0], self.tenant_admin_url)
        self.assertEqual(client.session.get('tenant_id'), str(self.tenant.id))

    def test_user_without_tenant_revisiting_login_does_not_404(self):
        client = Client(HTTP_HOST=self.host)
        client.force_login(self.orphan_user)

        response = client.get(self.login_url)
        self.assertEqual(response.status_code, 200)

    def test_post_login_then_back_to_login_for_super_admin_and_owner(self):
        super_client = Client(HTTP_HOST=self.host)
        post_resp = super_client.post(
            self.login_url,
            {'phone_number': '0900000001', 'password': 'password123'},
        )
        self.assertRedirects(post_resp, self.platform_url)
        back_resp = super_client.get(self.login_url)
        self.assertRedirects(back_resp, self.platform_url)

        owner_client = Client(HTTP_HOST=self.host)
        owner_post = owner_client.post(
            self.login_url,
            {'phone_number': '0900000002', 'password': 'password123'},
            follow=True,
        )
        self.assertEqual(owner_post.status_code, 200)
        owner_back = owner_client.get(self.login_url, follow=True)
        self.assertEqual(owner_back.status_code, 200)
        self.assertEqual(owner_back.redirect_chain[-1][0], self.tenant_admin_url)
