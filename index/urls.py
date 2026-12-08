from django.urls import path
from django.views.generic import TemplateView
from .views import (
    check_subscription_payment_status,
    current_user_profile,
    delete_account_api,
    home,
    initiate_subscription_payment,
    list_active_banners,
    list_hymn_recordings,
    login_user,
    record_device_activity,
    register_user,
    submit_recording,
    toggle_recording_like,
    web_subscribe_view,
)

urlpatterns = [
    path("", home, name="home"),
    path("subscribe/", web_subscribe_view, name="web_subscribe"),
    path("privacy-policy/", TemplateView.as_view(template_name="privancy.html"), name="privacy_policy"),
    path("delete-account/", TemplateView.as_view(template_name="delete-account.html"), name="delete_account"),
    path("api/auth/me/", current_user_profile, name="current_user_profile"),
    path("api/banners/", list_active_banners, name="list_active_banners"),
    path("api/track-activity/", record_device_activity, name="track_activity"),
    path("api/auth/register/", register_user, name="register_user"),
    path("api/auth/login/", login_user, name="login_user"),
    path("api/auth/delete-account/", delete_account_api, name="delete_account_api"),
    path("api/hymns/<int:hymn_number>/recordings/", list_hymn_recordings, name="list_hymn_recordings"),
    path("api/recordings/submit/", submit_recording, name="submit_recording"),
    path("api/recordings/<int:recording_id>/toggle-like/", toggle_recording_like, name="toggle_recording_like"),
    path("api/payments/initiate_payment/", initiate_subscription_payment, name="initiate_subscription_payment"),
    path("api/payments/status/<str:reference>/", check_subscription_payment_status, name="check_subscription_payment_status"),
]