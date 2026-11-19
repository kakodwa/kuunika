from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import path, include, re_path
from index.views import PrivacyPolicyView,DeleteAccount

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', include('index.urls')),
    path("privacy/", PrivacyPolicyView.as_view(), name="privacy_policy"),
    path("delete-account/",DeleteAccount.as_view(),name="delete-account"),
]


# Serve media files during development
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)