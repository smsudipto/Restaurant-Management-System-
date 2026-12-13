from django.conf import settings
from django.urls import include, path
from django.conf.urls.static import static

from accounts.admin import admin_site


urlpatterns = [
    path("admin/", admin_site.urls),
    path("api/", include("accounts.urls")),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
