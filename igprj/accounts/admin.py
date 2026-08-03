#admin.py
from django.contrib import admin
from accounts.models import Profile, Post, Reel, Follow


@admin.register(Profile)
class ProfileAdmin(admin.ModelAdmin):
    list_display = ["user", "is_public"]
    list_filter = ["is_public"]
    search_fields = ["user__username"]


@admin.register(Post)
class PostAdmin(admin.ModelAdmin):
    list_display = ["user", "caption", "created"]
    ordering = ["-created"]
    search_fields = ["user__user__username", "caption"]


@admin.register(Reel)
class ReelAdmin(admin.ModelAdmin):
    list_display = ["user", "caption", "created"]
    ordering = ["-created"]
    search_fields = ["user__user__username"]


@admin.register(Follow)
class FollowAdmin(admin.ModelAdmin):
    list_display = ["follower", "following", "created"]
    ordering = ["-created"]
    search_fields = ["follower__user__username", "following__user__username"]