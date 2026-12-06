from django.contrib import admin
from django.utils.html import format_html
from .models import AppInstall, HymnRecording, RecordingLike, SingerProfile, SubscriptionPayment,PromoBanner


@admin.register(PromoBanner)
class PromoBannerAdmin(admin.ModelAdmin):
    list_display = ("title", "hymn_number", "order", "is_active", "created_at")
    list_editable = ("order", "is_active")
    search_fields = ("title", "subtitle")

@admin.register(SubscriptionPayment)
class SubscriptionPaymentAdmin(admin.ModelAdmin):
    list_display = (
        "tx_ref",
        "user",
        "plan_name",
        "amount_mwk",
        "church_share_mwk",
        "developer_share_mwk",
        "payment_channel",
        "status",
        "paid_at",
    )
    list_filter = ("status", "plan_name", "payment_channel")
    search_fields = ("tx_ref", "user__username")
    readonly_fields = ("church_share_mwk", "developer_share_mwk", "paid_at", "created_at")

@admin.register(AppInstall)
class AppInstallAdmin(admin.ModelAdmin):
    list_display = ('device_id', 'installed_at', 'last_active', 'open_count', 'app_version')
    search_fields = ('device_id',)

@admin.register(HymnRecording)
class HymnRecordingAdmin(admin.ModelAdmin):
    list_display = (
        "hymn_number",
        "singer_name",
        "status",
        "likes_count",
        "duration_seconds",
        "audio_player",
        "created_at",
    )
    list_filter = ("status", "hymn_number", "created_at")
    search_fields = ("singer_name", "hymn_number", "user__username")
    actions = ["approve_recordings", "reject_recordings"]

    @admin.display(description="Listen")
    def audio_player(self, obj):
        if obj.audio_url:
            return format_html(
                '<audio controls preload="none" style="height: 32px;">'
                '<source src="{}" type="audio/mp4">'
                "</audio>",
                obj.audio_url,
            )
        return "No audio"

    @admin.action(description="Approve selected recordings")
    def approve_recordings(self, request, queryset):
        queryset.update(status=HymnRecording.Status.APPROVED)

    @admin.action(description="Reject selected recordings")
    def reject_recordings(self, request, queryset):
        queryset.update(status=HymnRecording.Status.REJECTED)


admin.site.register(SingerProfile)
admin.site.register(RecordingLike)
