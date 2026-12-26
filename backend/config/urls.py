from django.contrib import admin
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularRedocView, SpectacularSwaggerView
from rest_framework.routers import DefaultRouter
from rest_framework_simplejwt.views import TokenRefreshView

from apps.billing.views import InvoiceViewSet
from apps.clients.views import ClientViewSet, IdentityCheckViewSet
from apps.communications.views import MessageViewSet, NotificationViewSet
from apps.documents.views import DocumentVersionDownloadView, DocumentViewSet, TemplateViewSet
from apps.legal.views import DeadlineViewSet, LegalMatterViewSet, MatterTaskViewSet
from apps.notary.views import (
    AppointmentViewSet,
    NotarialActViewSet,
    NotaryJournalEntryViewSet,
    PublicBookingView,
    ServiceViewSet,
)
from apps.reports.views import ReportsExportView, ReportsOverviewView
from apps.tenancy.views import (
    AuditEventViewSet,
    LoginView,
    MeView,
    MetaView,
    OfficeViewSet,
    PasswordResetDemoView,
    PublicTenantDetailView,
    PublicTenantListView,
    RegisterClientView,
    TenantViewSet,
    UserViewSet,
)

router = DefaultRouter()
# Tenancy & Admin
router.register(r"tenants", TenantViewSet, basename="tenant")
router.register(r"offices", OfficeViewSet, basename="office")
router.register(r"users", UserViewSet, basename="user")
router.register(r"audit-events", AuditEventViewSet, basename="audit-event")
# Clients & Identity
router.register(r"clients", ClientViewSet, basename="client")
router.register(r"identity-checks", IdentityCheckViewSet, basename="identity-check")
# Notary
router.register(r"services", ServiceViewSet, basename="service")
router.register(r"appointments", AppointmentViewSet, basename="appointment")
router.register(r"notarial-acts", NotarialActViewSet, basename="notarial-act")
router.register(r"journal-entries", NotaryJournalEntryViewSet, basename="journal-entry")
# Legal
router.register(r"matters", LegalMatterViewSet, basename="matter")
router.register(r"tasks", MatterTaskViewSet, basename="task")
router.register(r"deadlines", DeadlineViewSet, basename="deadline")
# Documents & Templates
router.register(r"documents", DocumentViewSet, basename="document")
router.register(r"templates", TemplateViewSet, basename="template")
# Billing & Communications
router.register(r"invoices", InvoiceViewSet, basename="invoice")
router.register(r"messages", MessageViewSet, basename="message")
router.register(r"notifications", NotificationViewSet, basename="notification")

api_v1_patterns = [
    path("meta/", MetaView.as_view(), name="api-meta"),
    # Auth
    path("auth/login/", LoginView.as_view(), name="auth-login"),
    path("auth/refresh/", TokenRefreshView.as_view(), name="auth-refresh"),
    path("auth/register-client/", RegisterClientView.as_view(), name="auth-register-client"),
    path("auth/me/", MeView.as_view(), name="auth-me"),
    path("auth/password-reset/", PasswordResetDemoView.as_view(), name="auth-password-reset"),
    # Public Directory & Booking
    path("public/tenants/", PublicTenantListView.as_view(), name="public-tenants"),
    path("public/tenants/<slug:slug>/", PublicTenantDetailView.as_view(), name="public-tenant-detail"),
    path("public/bookings/", PublicBookingView.as_view(), name="public-bookings"),
    # Protected Document Version Download
    path(
        "documents/versions/<uuid:pk>/download/",
        DocumentVersionDownloadView.as_view(),
        name="document-version-download",
    ),
    # Reports & Analytics
    path("reports/overview/", ReportsOverviewView.as_view(), name="reports-overview"),
    path("reports/export/", ReportsExportView.as_view(), name="reports-export"),
    # Router endpoints
    path("", include(router.urls)),
]

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/v1/", include(api_v1_patterns)),
    # OpenAPI / Swagger Docs
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path("api/docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="swagger-ui"),
    path("api/redoc/", SpectacularRedocView.as_view(url_name="schema"), name="redoc"),
]

