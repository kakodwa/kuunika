from datetime import timedelta
from decimal import Decimal
from django.contrib.auth.models import User
from django.db import models
from django.utils import timezone



class PromoBanner(models.Model):
    title = models.CharField(max_length=120)
    subtitle = models.CharField(max_length=200, blank=True)
    image_url = models.URLField(help_text="Cloudinary or hosted image URL (16:9 recommended)")
    hymn_number = models.PositiveIntegerField(
        null=True,
        blank=True,
        help_text="Optional: tapping banner opens this hymn number directly",
    )
    order = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["order", "-created_at"]

    def __str__(self):
        return self.title



class AppInstall(models.Model):
    device_id = models.CharField(max_length=100, unique=True)
    installed_at = models.DateTimeField(auto_now_add=True)
    last_active = models.DateTimeField(auto_now=True)
    open_count = models.PositiveIntegerField(default=1)
    app_version = models.CharField(max_length=20, default="1.0.0")

    def __str__(self):
        return f"{self.device_id} (Opened: {self.open_count} times)"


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


class SingerProfile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="singer_profile")
    display_name = models.CharField(max_length=100)
    congregation = models.CharField(max_length=120, blank=True, default="")
    is_subscribed = models.BooleanField(default=False)
    subscription_expires_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    @property
    def has_active_subscription(self):
        if not self.is_subscribed:
            return False
        if self.subscription_expires_at and self.subscription_expires_at < timezone.now():
            return False
        return True

    def __str__(self):
        return f"{self.display_name} ({self.user.username})"


class SubscriptionPayment(models.Model):
    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        SUCCESS = "SUCCESS", "Success"
        FAILED = "FAILED", "Failed"

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="subscription_payments")
    tx_ref = models.CharField(max_length=100, unique=True)
    plan_name = models.CharField(max_length=50, default="Monthly Choir Pass")
    duration_days = models.PositiveIntegerField(default=30)
    amount_mwk = models.DecimalField(max_digits=10, decimal_places=2)
    church_share_mwk = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("0.00"))
    developer_share_mwk = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("0.00"))
    payment_channel = models.CharField(max_length=60, blank=True, default="")
    status = models.CharField(max_length=15, choices=Status.choices, default=Status.PENDING)
    created_at = models.DateTimeField(auto_now_add=True)
    paid_at = models.DateTimeField(null=True, blank=True)

    def mark_successful(self, channel=""):
        if self.status == self.Status.SUCCESS:
            return
        self.status = self.Status.SUCCESS
        self.payment_channel = channel
        self.paid_at = timezone.now()
        # 60% Zambezi Evangelical Church, 40% Developer (IKpixels Invt.)
        self.church_share_mwk = (self.amount_mwk * Decimal("0.60")).quantize(Decimal("0.01"))
        self.developer_share_mwk = self.amount_mwk - self.church_share_mwk
        self.save()

        profile, _ = SingerProfile.objects.get_or_create(
            user=self.user,
            defaults={"display_name": self.user.username},
        )
        base_time = (
            profile.subscription_expires_at
            if profile.subscription_expires_at and profile.subscription_expires_at > timezone.now()
            else timezone.now()
        )
        profile.is_subscribed = True
        profile.subscription_expires_at = base_time + timedelta(days=self.duration_days)
        profile.save()

    def __str__(self):
        return f"{self.tx_ref} - {self.user.username} - MWK {self.amount_mwk} ({self.status})"