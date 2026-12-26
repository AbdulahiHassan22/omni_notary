from django.contrib import admin
from apps.tenancy.models import AuditEvent, Office, Tenant, User

admin.site.register(Tenant)
admin.site.register(Office)
admin.site.register(User)
admin.site.register(AuditEvent)
