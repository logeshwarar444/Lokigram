from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User
from django.contrib import messages
from django.http import JsonResponse
from django.shortcuts import render, redirect, get_object_or_404
from django.views.decorators.http import require_POST
from django.core.paginator import Paginator
from django.db.models import Q, Count
from django.urls import reverse

from accounts.models import (
    Profile, Post, Reel, Follow, Message,
    PostLike, ReelLike,
    PostComment, PostSubComment,
    ReelComment, ReelSubComment,
)
from accounts.events import broadcaster, sse_stream


# ── Auth ──────────────────────────────────────────

def index(request):
    """Landing route: send authenticated users home, everyone else to login."""
    if request.user.is_authenticated:
        return redirect("home")
    return redirect("login")


def register_view(request):
    if request.user.is_authenticated:
        return redirect("home")

    if request.method == "POST":
        form = UserCreationForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            messages.success(request, "Welcome to LokiGram! Your account was created.")
            return redirect("home")
    else:
        form = UserCreationForm()

    return render(request, "register.html", {"form": form})


def login_view(request):
    if request.user.is_authenticated:
        return redirect("home")

    if request.method == "POST":
        username = request.POST.get("username", "").strip()
        password = request.POST.get("password", "")
        user = authenticate(request, username=username, password=password)
        if user is not None:
            login(request, user)
            return redirect("home")
        messages.error(request, "Invalid username or password.")

    return render(request, "login.html")


def logout_view(request):
    logout(request)
    return redirect("login")


# ── Core pages ────────────────────────────────────

def is_ajax(request):
    return (
        request.headers.get("x-requested-with") == "XMLHttpRequest"
        or "application/json" in request.headers.get("Accept", "")
    )


@login_required
def home(request):
    profile = request.user.profile

    my_posts = profile.posts.all()
    my_reels = profile.reels.all()

    followers_count = Follow.objects.filter(following=profile).count()
    following_count = Follow.objects.filter(follower=profile).count()

    following_ids = set(
        Follow.objects.filter(follower=profile).values_list("following_id", flat=True)
    )

    # 1. Users Section (Suggestions): Only display users who have uploaded at least 1 public Post OR Reel
    # Requirement: Maximum 10 users who the logged in user doesn't follow
    profiles = (
        Profile.objects.exclude(id=profile.id)
        .exclude(id__in=following_ids)
        .filter(is_public=True)
        .annotate(
            num_posts=Count("posts", distinct=True),
            num_reels=Count("reels", distinct=True),
        )
        .filter(Q(num_posts__gt=0) | Q(num_reels__gt=0))
        .select_related("user")[:10]
    )

    # 2 & 3. Feed Section & Rules: Public posts/reels or posts/reels from followed users
    public_or_followed = Q(user__is_public=True) | Q(user__id__in=following_ids) | Q(user=profile)

    feed_posts_qs = (
        Post.objects.filter(public_or_followed)
        .select_related("user__user")
        .prefetch_related("post_likes", "post_comments")
        .order_by("-created")
    )

    feed_reels_qs = (
        Reel.objects.filter(public_or_followed)
        .select_related("user__user")
        .prefetch_related("reel_likes", "reel_comments")
        .order_by("-created")
    )

    # Pagination: limit 5 posts & 5 reels per page
    post_page_num = request.GET.get("post_page", 1)
    reel_page_num = request.GET.get("reel_page", 1)

    post_paginator = Paginator(feed_posts_qs, 5)
    reel_paginator = Paginator(feed_reels_qs, 5)

    feed_posts = post_paginator.get_page(post_page_num)
    feed_reels = reel_paginator.get_page(reel_page_num)

    my_liked_post_ids = set(
        PostLike.objects.filter(user=profile).values_list("post_id", flat=True)
    )
    my_liked_reel_ids = set(
        ReelLike.objects.filter(user=profile).values_list("reel_id", flat=True)
    )

    context = {
        "my_posts": my_posts,
        "my_reels": my_reels,
        "followers_count": followers_count,
        "following_count": following_count,
        "following_ids": following_ids,
        "profiles": profiles,
        "feed_posts": feed_posts,
        "feed_reels": feed_reels,
        "my_liked_post_ids": my_liked_post_ids,
        "my_liked_reel_ids": my_liked_reel_ids,
    }
    return render(request, "home.html", context)


@login_required
def feed_api(request):
    """AJAX endpoint for infinite scrolling feed pages."""
    profile = request.user.profile
    following_ids = set(
        Follow.objects.filter(follower=profile).values_list("following_id", flat=True)
    )
    public_or_followed = Q(user__is_public=True) | Q(user__id__in=following_ids) | Q(user=profile)

    page_num = request.GET.get("page", 1)
    feed_posts_qs = (
        Post.objects.filter(public_or_followed)
        .select_related("user__user")
        .prefetch_related("post_likes", "post_comments")
        .order_by("-created")
    )
    feed_reels_qs = (
        Reel.objects.filter(public_or_followed)
        .select_related("user__user")
        .prefetch_related("reel_likes", "reel_comments")
        .order_by("-created")
    )

    post_paginator = Paginator(feed_posts_qs, 5)
    reel_paginator = Paginator(feed_reels_qs, 5)

    post_page = post_paginator.get_page(page_num)
    reel_page = reel_paginator.get_page(page_num)

    my_liked_post_ids = set(
        PostLike.objects.filter(user=profile).values_list("post_id", flat=True)
    )
    my_liked_reel_ids = set(
        ReelLike.objects.filter(user=profile).values_list("reel_id", flat=True)
    )

    posts_data = []
    for post in post_page:
        posts_data.append({
            "id": post.id,
            "type": "post",
            "username": post.user.user.username,
            "full_name": post.user.user.get_full_name() or post.user.user.username,
            "avatar": post.user.profile_image.url,
            "media_url": post.image.url,
            "caption": post.caption,
            "created": post.created.strftime("%b %d, %Y"),
            "like_count": post.post_likes.count(),
            "comment_count": post.post_comments.count(),
            "liked": post.id in my_liked_post_ids,
            "is_owner": post.user == profile,
            "profile_url": reverse("user_profile", kwargs={"username": post.user.user.username}),
        })

    reels_data = []
    for reel in reel_page:
        reels_data.append({
            "id": reel.id,
            "type": "reel",
            "username": reel.user.user.username,
            "full_name": reel.user.user.get_full_name() or reel.user.user.username,
            "avatar": reel.user.profile_image.url,
            "media_url": reel.video.url,
            "caption": reel.caption,
            "created": reel.created.strftime("%b %d, %Y"),
            "like_count": reel.reel_likes.count(),
            "comment_count": reel.reel_comments.count(),
            "liked": reel.id in my_liked_reel_ids,
            "is_owner": reel.user == profile,
            "profile_url": reverse("user_profile", kwargs={"username": reel.user.user.username}),
        })

    return JsonResponse({
        "ok": True,
        "has_next": post_page.has_next() or reel_page.has_next(),
        "posts": posts_data,
        "reels": reels_data,
    })


@login_required
def profile_page(request):
    profile = request.user.profile

    if request.method == "POST":
        if request.FILES.get("profile_image"):
            profile.profile_image = request.FILES["profile_image"]
        if "bio" in request.POST:
            profile.bio = request.POST.get("bio", "").strip()
        profile.save()
        messages.success(request, "Profile updated.")
        return redirect("profile")

    return render(request, "profile.html", {"profile": profile})


@login_required
def toggle_profile(request):
    if request.method == "POST":
        profile = request.user.profile
        profile.is_public = not profile.is_public
        profile.save()
    return redirect(request.META.get("HTTP_REFERER", "home"))


# ── Content creation ──────────────────────────────

@login_required
def create_post(request):
    if request.method == "POST" and request.FILES.get("image"):
        post = Post.objects.create(
            user=request.user.profile,
            image=request.FILES["image"],
            caption=request.POST.get("caption", "").strip(),
        )

        post_data = {
            "id": post.id,
            "type": "post",
            "username": post.user.user.username,
            "full_name": post.user.user.get_full_name() or post.user.user.username,
            "avatar": post.user.profile_image.url,
            "media_url": post.image.url,
            "caption": post.caption,
            "created": post.created.strftime("%b %d, %Y"),
            "like_count": 0,
            "comment_count": 0,
            "liked": False,
            "is_owner": True,
            "profile_url": reverse("user_profile", kwargs={"username": post.user.user.username}),
        }

        # Broadcast SSE event to all connected users
        broadcaster.broadcast("new_post", post_data)

        if is_ajax(request):
            return JsonResponse({"ok": True, "post": post_data})

        messages.success(request, "Post published.")
    return redirect("home")


@login_required
def create_reel(request):
    if request.method == "POST" and request.FILES.get("video"):
        reel = Reel.objects.create(
            user=request.user.profile,
            video=request.FILES["video"],
            caption=request.POST.get("caption", "").strip(),
        )

        reel_data = {
            "id": reel.id,
            "type": "reel",
            "username": reel.user.user.username,
            "full_name": reel.user.user.get_full_name() or reel.user.user.username,
            "avatar": reel.user.profile_image.url,
            "media_url": reel.video.url,
            "caption": reel.caption,
            "created": reel.created.strftime("%b %d, %Y"),
            "like_count": 0,
            "comment_count": 0,
            "liked": False,
            "is_owner": True,
            "profile_url": reverse("user_profile", kwargs={"username": reel.user.user.username}),
        }

        # Broadcast SSE event to all connected users
        broadcaster.broadcast("new_reel", reel_data)

        if is_ajax(request):
            return JsonResponse({"ok": True, "reel": reel_data})

        messages.success(request, "Reel published.")
    return redirect("home")


# ── Post Detail & Interactions ─────────────────────

@login_required
def post_detail(request, post_id):
    post = get_object_or_404(Post, id=post_id)
    my_profile = request.user.profile
    liked = PostLike.objects.filter(user=my_profile, post=post).exists()
    comments = post.post_comments.select_related("user__user").prefetch_related(
        "sub_comments__user__user"
    )
    return render(request, "post_detail.html", {
        "post": post,
        "liked": liked,
        "comments": comments,
        "like_count": post.post_likes.count(),
    })


@login_required
@require_POST
def toggle_post_like(request, post_id):
    post = get_object_or_404(Post, id=post_id)
    profile = request.user.profile
    like, created = PostLike.objects.get_or_create(user=profile, post=post)
    if not created:
        like.delete()
        liked = False
    else:
        liked = True
    count = post.post_likes.count()

    broadcaster.broadcast("like_post", {
        "post_id": post.id,
        "count": count,
        "username": request.user.username,
        "liked": liked,
    })

    return JsonResponse({"liked": liked, "count": count})


@login_required
@require_POST
def add_post_comment(request, post_id):
    post = get_object_or_404(Post, id=post_id)
    text = request.POST.get("text", "").strip()
    if text:
        comment = PostComment.objects.create(user=request.user.profile, post=post, text=text)
        comment_data = {
            "ok": True,
            "post_id": post.id,
            "comment_id": comment.id,
            "username": request.user.username,
            "avatar": request.user.profile.profile_image.url,
            "text": comment.text,
            "created": comment.created.strftime("%b %d, %Y"),
            "comment_count": post.post_comments.count(),
        }
        broadcaster.broadcast("comment_post", comment_data)
        return JsonResponse(comment_data)
    return JsonResponse({"ok": False}, status=400)


@login_required
def get_post_comments(request, post_id):
    """Return all comments (with sub-comments) for a post as JSON."""
    post = get_object_or_404(Post, id=post_id)
    comments = post.post_comments.select_related("user__user").prefetch_related(
        "sub_comments__user__user"
    )
    data = []
    for c in comments:
        subs = [
            {
                "sub_id": s.id,
                "username": s.user.user.username,
                "avatar": s.user.profile_image.url,
                "text": s.text,
                "created": s.created.strftime("%b %d, %Y"),
            }
            for s in c.sub_comments.all()
        ]
        data.append({
            "comment_id": c.id,
            "username": c.user.user.username,
            "avatar": c.user.profile_image.url,
            "text": c.text,
            "created": c.created.strftime("%b %d, %Y"),
            "sub_comments": subs,
        })
    return JsonResponse({"ok": True, "comments": data})


@login_required
@require_POST
def delete_post(request, post_id):
    post = get_object_or_404(Post, id=post_id)
    if post.user == request.user.profile:
        post.delete()
        broadcaster.broadcast("delete_post", {"post_id": post_id})
        if is_ajax(request):
            return JsonResponse({"ok": True, "post_id": post_id})
    return redirect("home")


@login_required
@require_POST
def add_post_subcomment(request, comment_id):
    comment = get_object_or_404(PostComment, id=comment_id)
    text = request.POST.get("text", "").strip()
    if text:
        sub = PostSubComment.objects.create(user=request.user.profile, comment=comment, text=text)
        return JsonResponse({
            "ok": True,
            "sub_id": sub.id,
            "username": request.user.username,
            "avatar": request.user.profile.profile_image.url,
            "text": sub.text,
            "created": sub.created.strftime("%b %d, %Y"),
        })
    return JsonResponse({"ok": False}, status=400)


# ── Reel Detail & Interactions ─────────────────────

@login_required
def reel_detail(request, reel_id):
    reel = get_object_or_404(Reel, id=reel_id)
    my_profile = request.user.profile
    liked = ReelLike.objects.filter(user=my_profile, reel=reel).exists()
    comments = reel.reel_comments.select_related("user__user").prefetch_related(
        "sub_comments__user__user"
    )
    return render(request, "reel_detail.html", {
        "reel": reel,
        "liked": liked,
        "comments": comments,
        "like_count": reel.reel_likes.count(),
    })


@login_required
@require_POST
def toggle_reel_like(request, reel_id):
    reel = get_object_or_404(Reel, id=reel_id)
    profile = request.user.profile
    like, created = ReelLike.objects.get_or_create(user=profile, reel=reel)
    if not created:
        like.delete()
        liked = False
    else:
        liked = True
    count = reel.reel_likes.count()

    broadcaster.broadcast("like_reel", {
        "reel_id": reel.id,
        "count": count,
        "username": request.user.username,
        "liked": liked,
    })

    return JsonResponse({"liked": liked, "count": count})


@login_required
@require_POST
def add_reel_comment(request, reel_id):
    reel = get_object_or_404(Reel, id=reel_id)
    text = request.POST.get("text", "").strip()
    if text:
        comment = ReelComment.objects.create(user=request.user.profile, reel=reel, text=text)
        comment_data = {
            "ok": True,
            "reel_id": reel.id,
            "comment_id": comment.id,
            "username": request.user.username,
            "avatar": request.user.profile.profile_image.url,
            "text": comment.text,
            "created": comment.created.strftime("%b %d, %Y"),
            "comment_count": reel.reel_comments.count(),
        }
        broadcaster.broadcast("comment_reel", comment_data)
        return JsonResponse(comment_data)
    return JsonResponse({"ok": False}, status=400)


@login_required
@require_POST
def add_reel_subcomment(request, comment_id):
    comment = get_object_or_404(ReelComment, id=comment_id)
    text = request.POST.get("text", "").strip()
    if text:
        sub = ReelSubComment.objects.create(user=request.user.profile, comment=comment, text=text)
        return JsonResponse({
            "ok": True,
            "sub_id": sub.id,
            "username": request.user.username,
            "avatar": request.user.profile.profile_image.url,
            "text": sub.text,
            "created": sub.created.strftime("%b %d, %Y"),
        })
    return JsonResponse({"ok": False}, status=400)


@login_required
def get_reel_comments(request, reel_id):
    """Return all comments (with sub-comments) for a reel as JSON."""
    reel = get_object_or_404(Reel, id=reel_id)
    comments = reel.reel_comments.select_related("user__user").prefetch_related(
        "sub_comments__user__user"
    )
    data = []
    for c in comments:
        subs = [
            {
                "sub_id": s.id,
                "username": s.user.user.username,
                "avatar": s.user.profile_image.url,
                "text": s.text,
                "created": s.created.strftime("%b %d, %Y"),
            }
            for s in c.sub_comments.all()
        ]
        data.append({
            "comment_id": c.id,
            "username": c.user.user.username,
            "avatar": c.user.profile_image.url,
            "text": c.text,
            "created": c.created.strftime("%b %d, %Y"),
            "sub_comments": subs,
        })
    return JsonResponse({"ok": True, "comments": data})


@login_required
@require_POST
def delete_reel(request, reel_id):
    reel = get_object_or_404(Reel, id=reel_id)
    if reel.user == request.user.profile:
        reel.delete()
        broadcaster.broadcast("delete_reel", {"reel_id": reel_id})
        if is_ajax(request):
            return JsonResponse({"ok": True, "reel_id": reel_id})
    return redirect("home")


# ── Social ────────────────────────────────────────

@login_required
def user_profile(request, username):
    target_user = get_object_or_404(User, username=username)
    profile = target_user.profile

    followers_count = Follow.objects.filter(following=profile).count()
    following_count = Follow.objects.filter(follower=profile).count()

    is_following = Follow.objects.filter(
        follower=request.user.profile, following=profile
    ).exists()

    private_account = (
        not profile.is_public
        and profile.user != request.user
        and not is_following
    )

    my_liked_post_ids = set(
        PostLike.objects.filter(user=request.user.profile).values_list("post_id", flat=True)
    )
    my_liked_reel_ids = set(
        ReelLike.objects.filter(user=request.user.profile).values_list("reel_id", flat=True)
    )

    context = {
        "profile": profile,
        "followers_count": followers_count,
        "following_count": following_count,
        "is_following": is_following,
        "private_account": private_account,
        "my_liked_post_ids": my_liked_post_ids,
        "my_liked_reel_ids": my_liked_reel_ids,
    }
    return render(request, "user_profile.html", context)


@login_required
def toggle_follow(request, username):
    if request.method == "POST":
        target_user = get_object_or_404(User, username=username)
        target_profile = target_user.profile

        following = False
        if target_profile != request.user.profile:
            follow, created = Follow.objects.get_or_create(
                follower=request.user.profile,
                following=target_profile,
            )
            if not created:
                follow.delete()
                following = False
            else:
                following = True

            followers_count = Follow.objects.filter(following=target_profile).count()

            broadcaster.broadcast("follow_user", {
                "target_username": username,
                "follower_username": request.user.username,
                "following": following,
                "followers_count": followers_count,
            })

            if is_ajax(request):
                return JsonResponse({
                    "ok": True,
                    "following": following,
                    "followers_count": followers_count,
                    "target_username": username
                })

    return redirect(request.META.get("HTTP_REFERER", "home"))


# ── Messaging ─────────────────────────────────────

@login_required
def inbox(request):
    """Show a list of unique conversation partners."""
    my_profile = request.user.profile

    sent_to = Message.objects.filter(sender=my_profile).values_list("receiver_id", flat=True)
    received_from = Message.objects.filter(receiver=my_profile).values_list("sender_id", flat=True)
    partner_ids = set(list(sent_to) + list(received_from))
    partners = Profile.objects.filter(id__in=partner_ids).select_related("user")

    unread_count = Message.objects.filter(receiver=my_profile, is_read=False).count()

    return render(request, "inbox.html", {
        "partners": partners,
        "unread_count": unread_count,
    })


@login_required
def conversation(request, username):
    """Show (and send) messages between the current user and `username`."""
    other_user = get_object_or_404(User, username=username)
    other_profile = other_user.profile
    my_profile = request.user.profile

    if request.method == "POST":
        body = request.POST.get("body", "").strip()
        if body:
            msg = Message.objects.create(sender=my_profile, receiver=other_profile, body=body)
            msg_data = {
                "id": msg.id,
                "sender": my_profile.user.username,
                "receiver": other_profile.user.username,
                "body": msg.body,
                "created": msg.created.strftime("%I:%M %p"),
            }
            broadcaster.broadcast("new_message", msg_data)
            if is_ajax(request):
                return JsonResponse({"ok": True, "message": msg_data})
        return redirect("conversation", username=username)

    Message.objects.filter(sender=other_profile, receiver=my_profile, is_read=False).update(is_read=True)

    msgs = Message.objects.filter(
        sender=my_profile, receiver=other_profile
    ) | Message.objects.filter(
        sender=other_profile, receiver=my_profile
    )
    msgs = msgs.order_by("created")

    return render(request, "conversation.html", {
        "other_profile": other_profile,
        "msgs": msgs,
    })


@login_required
def send_message(request, username):
    """Quick send from the user-profile page — redirects to the conversation."""
    return redirect("conversation", username=username)


@login_required
def search_api(request):
    """AJAX endpoint for searching users and reels."""
    q = request.GET.get("q", "").strip()
    if not q:
        return JsonResponse({"ok": True, "users": [], "reels": []})

    current_profile = request.user.profile
    following_ids = set(
        Follow.objects.filter(follower=current_profile).values_list("following_id", flat=True)
    )

    # 1. Search Users (by username, first/last name, or bio)
    users_qs = (
        Profile.objects.filter(
            Q(user__username__icontains=q)
            | Q(user__first_name__icontains=q)
            | Q(user__last_name__icontains=q)
            | Q(bio__icontains=q)
        )
        .select_related("user")
        .distinct()[:10]
    )

    users_data = []
    for prof in users_qs:
        full_name = prof.user.get_full_name() or prof.user.username
        users_data.append({
            "id": prof.id,
            "username": prof.user.username,
            "full_name": full_name,
            "avatar": prof.profile_image.url,
            "bio": prof.bio,
            "is_following": prof.id in following_ids,
            "is_self": prof == current_profile,
            "profile_url": reverse("user_profile", kwargs={"username": prof.user.username}),
        })

    # 2. Search Reels (by caption or creator username/name)
    reels_qs = (
        Reel.objects.filter(
            Q(caption__icontains=q)
            | Q(user__user__username__icontains=q)
            | Q(user__user__first_name__icontains=q)
            | Q(user__user__last_name__icontains=q)
        )
        .select_related("user__user")
        .distinct()[:10]
    )

    reels_data = []
    for reel in reels_qs:
        reels_data.append({
            "id": reel.id,
            "username": reel.user.user.username,
            "avatar": reel.user.profile_image.url,
            "media_url": reel.video.url,
            "caption": reel.caption,
            "created": reel.created.strftime("%b %d, %Y"),
            "like_count": reel.like_count(),
            "comment_count": reel.comment_count(),
            "reel_url": reverse("reel_detail", kwargs={"reel_id": reel.id}),
            "profile_url": reverse("user_profile", kwargs={"username": reel.user.user.username}),
        })

    return JsonResponse({
        "ok": True,
        "users": users_data,
        "reels": reels_data,
    })

