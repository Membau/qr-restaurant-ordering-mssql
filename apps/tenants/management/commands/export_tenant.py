from django.core.management.base import BaseCommand, CommandError
from apps.tenants.models import Tenant
from apps.tenants.json_store import export_tenant_data


class Command(BaseCommand):
    help = 'Export all business data for a tenant to a JSON file.'

    def add_arguments(self, parser):
        parser.add_argument(
            'subdomain',
            nargs='?',
            default=None,
            help='Subdomain of the tenant to export. Omit to export all tenants.',
        )

    def handle(self, *args, **options):
        subdomain = options['subdomain']

        if subdomain:
            tenants = Tenant.objects.filter(subdomain=subdomain)
            if not tenants.exists():
                raise CommandError(f"Tenant '{subdomain}' not found.")
        else:
            tenants = Tenant.objects.filter(is_active=True, is_deleted=False)

        for tenant in tenants:
            path = export_tenant_data(tenant)
            self.stdout.write(
                self.style.SUCCESS(f"[{tenant.subdomain}] Exported to: {path}")
            )
