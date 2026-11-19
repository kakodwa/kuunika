from django.urls import path
from .views import (
    list_hymn_recordings,
    login_user,
    record_device_activity,
    register_user,
    submit_recording,
    toggle_recording_like,
)

urlpatterns = [
    path("api/track-activity/", record_device_activity, name="track_activity"),
    path("api/auth/register/", register_user, name="register_user"),
    path("api/auth/login/", login_user, name="login_user"),
    path("api/hymns/<int:hymn_number>/recordings/", list_hymn_recordings, name="list_hymn_recordings"),
    path("api/recordings/submit/", submit_recording, name="submit_recording"),
    path("api/recordings/<int:recording_id>/toggle-like/", toggle_recording_like, name="toggle_recording_like"),
]