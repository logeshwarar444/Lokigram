#urls.py
from django.urls import path
from accounts import views

urlpatterns = [
    # ── Auth ──────────────────────────────────────────
    path("", views.index, name="index"),
    path("register/", views.register_view, name="register"),
    path("login/", views.login_view, name="login"),
    path("logout/", views.logout_view, name="logout"),

    # ── Core pages & Real-time APIs ───────────────────
    path("home/", views.home, name="home"),
    path("api/feed/", views.feed_api, name="feed_api"),
    path("api/search/", views.search_api, name="search_api"),
    path("feed/events/", views.sse_stream, name="sse_stream"),
    path("profile/", views.profile_page, name="profile"),
    path("toggle-profile/", views.toggle_profile, name="toggle_profile"),

    # ── Content creation ──────────────────────────────
    path("create-post/", views.create_post, name="create_post"),
    path("create-reel/", views.create_reel, name="create_reel"),

    # ── Post interactions ─────────────────────────────
    path("post/<int:post_id>/", views.post_detail, name="post_detail"),
    path("post/<int:post_id>/like/", views.toggle_post_like, name="toggle_post_like"),
    path("post/<int:post_id>/comment/", views.add_post_comment, name="add_post_comment"),
    path("post/<int:post_id>/comments/", views.get_post_comments, name="get_post_comments"),
    path("post/<int:post_id>/delete/", views.delete_post, name="delete_post"),
    path("post/comment/<int:comment_id>/reply/", views.add_post_subcomment, name="add_post_subcomment"),

    # ── Reel interactions ─────────────────────────────
    path("reel/<int:reel_id>/", views.reel_detail, name="reel_detail"),
    path("reel/<int:reel_id>/like/", views.toggle_reel_like, name="toggle_reel_like"),
    path("reel/<int:reel_id>/comment/", views.add_reel_comment, name="add_reel_comment"),
    path("reel/<int:reel_id>/comments/", views.get_reel_comments, name="get_reel_comments"),
    path("reel/<int:reel_id>/delete/", views.delete_reel, name="delete_reel"),
    path("reel/comment/<int:comment_id>/reply/", views.add_reel_subcomment, name="add_reel_subcomment"),

    # ── Social ────────────────────────────────────────
    path("user/<str:username>/", views.user_profile, name="user_profile"),
    path("follow/<str:username>/", views.toggle_follow, name="toggle_follow"),

    # ── Messaging ─────────────────────────────────────
    path("inbox/", views.inbox, name="inbox"),
    path("messages/<str:username>/", views.conversation, name="conversation"),
    path("message/<str:username>/", views.send_message, name="send_message"),
]