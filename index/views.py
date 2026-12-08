import json
import uuid
from decimal import Decimal
from django.shortcuts import render
from django.conf import settings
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
from django.core.paginator import Paginator

from .models import (
    AppInstall,
    HymnRecording,
    RecordingLike,
    SingerProfile,
    SubscriptionPayment,
    PromoBanner,HymnRecording 
)
from .paychangu_service import PayChanguService
from django.contrib.auth import authenticate, login




def home(request):
    approved_recordings_count = HymnRecording.objects.filter(
        status__iexact="approved"
    ).count()
    context = {
        "total_hymns": 122,
        "approved_recordings_count": approved_recordings_count,
    }
    return render(request, "home.html", context)

def web_subscribe_view(request):
    error = None
    if request.method == "POST" and request.POST.get("action") == "login":
        username = request.POST.get("username", "").strip()
        password = request.POST.get("password", "")
        user = authenticate(request, username=username, password=password)
        if user:
            login(request, user)
        else:
            error = "Invalid username or password. Use the same account you created in the app."

    profile = getattr(request.user, "singer_profile", None) if request.user.is_authenticated else None
    is_subscribed = profile.has_active_subscription if profile else False

    return render(
        request,
        "subscribe.html",
        {
            "error": error,
            "is_subscribed": is_subscribed,
            "profile": profile,
        },
    )


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def current_user_profile(request):
    profile = getattr(request.user, "singer_profile", None)
    return JsonResponse({
        "user_id": request.user.id,
        "username": request.user.username,
        "display_name": profile.display_name if profile else request.user.username,
        "congregation": profile.congregation if profile else "",
        "is_subscribed": profile.has_active_subscription if profile else False,
        "subscription_expires_at": (
            profile.subscription_expires_at.isoformat()
            if profile and profile.subscription_expires_at
            else None
        ),
    })


@api_view(["GET"])
def list_active_banners(request):
    banners = PromoBanner.objects.filter(is_active=True)[:6]
    data = [
        {
            "id": b.id,
            "title": b.title,
            "subtitle": b.subtitle,
            "image_url": b.image_url,
            "hymn_number": b.hymn_number,
        }
        for b in banners
    ]
    return JsonResponse({"banners": data})


class PrivacyPolicyView(TemplateView):
    template_name = "privancy.html"


class DeleteAccount(TemplateView):
    template_name = "delete-account.html"  # Make sure your file in templates/ has this exact name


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
    profile = SingerProfile.objects.create(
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
        "is_subscribed": profile.has_active_subscription,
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
    profile = getattr(user, "singer_profile", None)
    display_name = profile.display_name if profile else user.username
    is_subscribed = profile.has_active_subscription if profile else False

    return JsonResponse({
        "token": token.key,
        "user_id": user.id,
        "username": user.username,
        "display_name": display_name,
        "is_subscribed": is_subscribed,
    })


@api_view(["DELETE", "POST"])
@permission_classes([IsAuthenticated])
def delete_account_api(request):
    user = request.user
    if user.is_staff or user.is_superuser:
        return JsonResponse({"error": "Admin accounts cannot be deleted via API."}, status=403)

    user.delete()
    return JsonResponse({"status": "deleted", "message": "Account permanently deleted."})


@api_view(["GET"])
def list_hymn_recordings(request, hymn_number):
    sort_by = request.GET.get("sort", "top")
    page_number = int(request.GET.get("page", 1))
    page_size = min(int(request.GET.get("page_size", 15)), 50)

    qs = HymnRecording.objects.filter(status=HymnRecording.Status.APPROVED).select_related("user__singer_profile")
    if hymn_number > 0:
        qs = qs.filter(hymn_number=hymn_number)

    if sort_by == "newest":
        qs = qs.order_by("-created_at")
    else:
        qs = qs.order_by("-likes_count", "-created_at")

    paginator = Paginator(qs, page_size)
    page_obj = paginator.get_page(page_number)

    liked_ids = set()
    requester_subscribed = False
    if request.user.is_authenticated:
        liked_ids = set(
            RecordingLike.objects.filter(
                user=request.user,
                recording__in=page_obj.object_list,
            ).values_list("recording_id", flat=True)
        )
        req_profile = getattr(request.user, "singer_profile", None)
        requester_subscribed = req_profile.has_active_subscription if req_profile else False

    results = []
    for rec in page_obj.object_list:
        profile = getattr(rec.user, "singer_profile", None)
        congregation = profile.congregation if profile and profile.congregation else ""
        results.append(
            {
                "id": rec.id,
                "hymn_number": rec.hymn_number,
                "singer_name": rec.singer_name,
                "congregation": congregation,
                "audio_url": rec.audio_url if requester_subscribed else "",
                "duration_seconds": rec.duration_seconds,
                "likes_count": rec.likes_count,
                "is_liked": rec.id in liked_ids,
                "created_at": rec.created_at.isoformat(),
            }
        )

    return JsonResponse({
        "recordings": results,
        "page": page_obj.number,
        "has_next": page_obj.has_next(),
        "total_count": paginator.count,
    })


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def submit_recording(request):
    profile = getattr(request.user, "singer_profile", None)
    if not profile or not profile.has_active_subscription:
        return JsonResponse({"error": "Active Choir & Community Pass required to submit recordings."}, status=403)

    hymn_number = request.data.get("hymn_number")
    audio_url = request.data.get("audio_url")
    public_id = request.data.get("cloudinary_public_id", "")
    duration_seconds = request.data.get("duration_seconds", 0)

    if not hymn_number or not audio_url:
        return JsonResponse({"error": "hymn_number and audio_url are required"}, status=400)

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


PLANS = {
    "monthly": {"name": "Monthly Choir & Community Pass", "amount": Decimal("1000.00"), "days": 30},
    "yearly": {"name": "Annual Choir & Community Pass", "amount": Decimal("5000.00"), "days": 365},
}


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def initiate_subscription_payment(request):
    plan_key = request.data.get("plan", "monthly")
    payment_method = request.data.get("payment_method", "airtel_money")
    phone_number = request.data.get("phone_number", "")

    plan = PLANS.get(plan_key, PLANS["monthly"])
    tx_ref = f"NZK-{request.user.id}-{uuid.uuid4().hex[:10].upper()}"

    payment = SubscriptionPayment.objects.create(
        user=request.user,
        tx_ref=tx_ref,
        plan_name=plan["name"],
        duration_days=plan["days"],
        amount_mwk=plan["amount"],
    )

    service = PayChanguService()

    if payment_method in ("airtel_money", "tnm_mpamba"):
        result = service.initiate_mobile_money(payment, phone_number)
        if not result.get("success"):
            payment.status = SubscriptionPayment.Status.FAILED
            payment.save()
            return JsonResponse({"error": result.get("error", "Mobile money prompt failed")}, status=400)

        return JsonResponse({
            "payment_reference": tx_ref,
            "paychangu": result.get("data", {}),
        })

    # Visa / Card flow
    redirect_url = f"{settings.SITE_BASE_URL}/api/payments/status/{tx_ref}/"
    result = service.initiate_card_payment(payment, redirect_url=redirect_url)
    if not result.get("success"):
        payment.status = SubscriptionPayment.Status.FAILED
        payment.save()
        return JsonResponse({"error": result.get("error", "Card checkout failed")}, status=400)

    checkout_url = result.get("data", {}).get("data", {}).get("checkout_url", "")
    return JsonResponse({
        "payment_reference": tx_ref,
        "checkout_url": checkout_url,
    })


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def check_subscription_payment_status(request, reference):
    payment = SubscriptionPayment.objects.filter(tx_ref=reference, user=request.user).first()
    if not payment:
        return JsonResponse({"status": "not_found"}, status=404)

    if payment.status == SubscriptionPayment.Status.PENDING:
        service = PayChanguService()
        verify_res = service.verify_mobile_payment(reference)
        if verify_res.get("success"):
            status_str = (
                verify_res.get("data", {}).get("data", {}).get("status", "")
                or verify_res.get("data", {}).get("status", "")
            ).lower()
            if status_str in ("success", "completed"):
                payment.mark_successful(channel="PayChangu")
            elif status_str == "failed":
                payment.status = SubscriptionPayment.Status.FAILED
                payment.save()

    mapped_status = (
        "completed" if payment.status == SubscriptionPayment.Status.SUCCESS
        else "failed" if payment.status == SubscriptionPayment.Status.FAILED
        else "pending"
    )
    return JsonResponse({
        "status": mapped_status,
        "is_subscribed": payment.status == SubscriptionPayment.Status.SUCCESS,
    })