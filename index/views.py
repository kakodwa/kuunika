import json
from django.contrib.auth import authenticate
from django.contrib.auth.models import User
from django.db import transaction
from django.db.models import F
from django.http import JsonResponse
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from django.views.generic import TemplateView
from rest_framework.authtoken.models import Token
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny, IsAuthenticated

from .models import AppInstall, HymnRecording, RecordingLike, SingerProfile


class PrivacyPolicyView(TemplateView):
    template_name = "privancy.html"


class DeleteAccount(TemplateView):
    template_name = "delete-account.html"

@csrf_exempt
def record_device_activity(request):
    if request.method == "POST":
        try:
            data = json.loads(request.body)
            device_id = data.get("device_id")
            session_count = data.get("session_count", 1)
            app_version = data.get("app_version", "1.0.0")

            if not device_id:
                return JsonResponse({"error": "device_id is required"}, status=400)

            install_record, created = AppInstall.objects.get_or_create(
                device_id=device_id,
                defaults={
                    "open_count": session_count,
                    "app_version": app_version,
                },
            )

            if not created:
                install_record.open_count += session_count
                install_record.app_version = app_version
                install_record.last_active = timezone.now()
                install_record.save()

            return JsonResponse({
                "status": "success",
                "is_first_install": created,
                "total_opens": install_record.open_count,
            })

        except Exception as e:
            return JsonResponse({"error": str(e)}, status=500)

    return JsonResponse({"error": "POST method required"}, status=405)


@api_view(["POST"])
@permission_classes([AllowAny])
def register_user(request):
    username = request.data.get("username", "").strip()
    password = request.data.get("password", "")
    display_name = request.data.get("display_name", "").strip()
    congregation = request.data.get("congregation", "").strip()

    if not username or not password or not display_name:
        return JsonResponse({"error": "username, password, and display_name are required"}, status=400)

    if User.objects.filter(username=username).exists():
        return JsonResponse({"error": "Username already taken"}, status=400)

    user = User.objects.create_user(username=username, password=password)
    SingerProfile.objects.create(
        user=user,
        display_name=display_name,
        congregation=congregation,
    )
    token, _ = Token.objects.get_or_create(user=user)

    return JsonResponse({
        "token": token.key,
        "user_id": user.id,
        "username": user.username,
        "display_name": display_name,
    }, status=201)


@api_view(["POST"])
@permission_classes([AllowAny])
def login_user(request):
    username = request.data.get("username", "").strip()
    password = request.data.get("password", "")

    user = authenticate(username=username, password=password)
    if not user:
        return JsonResponse({"error": "Invalid credentials"}, status=401)

    token, _ = Token.objects.get_or_create(user=user)
    display_name = getattr(getattr(user, "singer_profile", None), "display_name", user.username)

    return JsonResponse({
        "token": token.key,
        "user_id": user.id,
        "username": user.username,
        "display_name": display_name,
    })


@api_view(["GET"])
@permission_classes([AllowAny])
def list_hymn_recordings(request, hymn_number):
    sort_by = request.query_params.get("sort", "top")
    qs = HymnRecording.objects.filter(status=HymnRecording.Status.APPROVED)

    if hymn_number > 0:
        qs = qs.filter(hymn_number=hymn_number)

    if sort_by == "newest":
        qs = qs.order_by("-created_at")
    else:
        qs = qs.order_by("-likes_count", "-created_at")

    liked_ids = set()
    if request.user.is_authenticated:
        liked_ids = set(
            RecordingLike.objects.filter(
                user=request.user, recording__in=qs
            ).values_list("recording_id", flat=True)
        )

    results = [
        {
            "id": rec.id,
            "hymn_number": rec.hymn_number,
            "singer_name": rec.singer_name,
            "audio_url": rec.audio_url,
            "duration_seconds": rec.duration_seconds,
            "likes_count": rec.likes_count,
            "is_liked": rec.id in liked_ids,
            "created_at": rec.created_at.isoformat(),
        }
        for rec in qs[:50]
    ]

    return JsonResponse({"recordings": results})


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def submit_recording(request):
    hymn_number = request.data.get("hymn_number")
    audio_url = request.data.get("audio_url")
    public_id = request.data.get("cloudinary_public_id", "")
    duration_seconds = request.data.get("duration_seconds", 0)

    if not hymn_number or not audio_url:
        return JsonResponse({"error": "hymn_number and audio_url are required"}, status=400)

    profile = getattr(request.user, "singer_profile", None)
    singer_name = profile.display_name if profile else request.user.username

    recording = HymnRecording.objects.create(
        hymn_number=int(hymn_number),
        user=request.user,
        singer_name=singer_name,
        audio_url=audio_url,
        cloudinary_public_id=public_id,
        duration_seconds=int(duration_seconds),
        status=HymnRecording.Status.PENDING,
    )

    return JsonResponse({
        "status": "pending_approval",
        "recording_id": recording.id,
        "message": "Recording submitted and awaiting moderator approval.",
    }, status=201)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def toggle_recording_like(request, recording_id):
    try:
        recording = HymnRecording.objects.get(
            id=recording_id, status=HymnRecording.Status.APPROVED
        )
    except HymnRecording.DoesNotExist:
        return JsonResponse({"error": "Recording not found"}, status=404)

    with transaction.atomic():
        like_obj, created = RecordingLike.objects.get_or_create(
            user=request.user,
            recording=recording,
        )
        if created:
            HymnRecording.objects.filter(id=recording.id).update(
                likes_count=F("likes_count") + 1
            )
            liked = True
        else:
            like_obj.delete()
            HymnRecording.objects.filter(id=recording.id, likes_count__gt=0).update(
                likes_count=F("likes_count") - 1
            )
            liked = False

    recording.refresh_from_db(fields=["likes_count"])
    return JsonResponse({
        "recording_id": recording.id,
        "is_liked": liked,
        "likes_count": recording.likes_count,
    })