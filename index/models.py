from django.db import models
from django.contrib.auth.models import User


class AppInstall(models.Model):
    device_id = models.CharField(max_length=100, unique=True)
    installed_at = models.DateTimeField(auto_now_add=True)
    last_active = models.DateTimeField(auto_now=True)
    open_count = models.PositiveIntegerField(default=1)
    app_version = models.CharField(max_length=20, default="1.0.0")

    def __str__(self):
        return f"{self.device_id} (Opened: {self.open_count} times)"


class SingerProfile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="singer_profile")
    display_name = models.CharField(max_length=100)
    congregation = models.CharField(max_length=120, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.display_name


class HymnRecording(models.Model):
    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending Review"
        APPROVED = "APPROVED", "Approved"
        REJECTED = "REJECTED", "Rejected"

    hymn_number = models.PositiveIntegerField(db_index=True)
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="recordings")
    singer_name = models.CharField(max_length=100)
    audio_url = models.URLField(max_length=500)
    cloudinary_public_id = models.CharField(max_length=255)
    duration_seconds = models.PositiveIntegerField(default=0)
    status = models.CharField(
        max_length=15,
        choices=Status.choices,
        default=Status.PENDING,
        db_index=True,
    )
    likes_count = models.PositiveIntegerField(default=0, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-likes_count", "-created_at"]

    def __str__(self):
        return f"Hymn {self.hymn_number} by {self.singer_name} ({self.status})"


class RecordingLike(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="recording_likes")
    recording = models.ForeignKey(HymnRecording, on_delete=models.CASCADE, related_name="likes")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["user", "recording"],
                name="unique_user_recording_like",
            )
        ]

    def __str__(self):
        return f"{self.user.username} -> Recording #{self.recording_id}"