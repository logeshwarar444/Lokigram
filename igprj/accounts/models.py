#models.py
from django.db import models
from django.contrib.auth.models import User


class Profile(models.Model):
    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name="profile"
    )
    profile_image = models.ImageField(
        upload_to="profile/",
        default="default.jpg"
    )
    bio = models.CharField(max_length=150, blank=True, default="")
    is_public = models.BooleanField(default=True)

    def __str__(self):
        return self.user.username


class Post(models.Model):
    user = models.ForeignKey(
        Profile,
        on_delete=models.CASCADE,
        related_name="posts"
    )
    image = models.ImageField(upload_to="posts/")
    caption = models.TextField(blank=True)
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created"]

    def __str__(self):
        return f"Post by {self.user.user.username}"

    def like_count(self):
        return self.post_likes.count()

    def comment_count(self):
        return self.post_comments.count()


class Reel(models.Model):
    user = models.ForeignKey(
        Profile,
        on_delete=models.CASCADE,
        related_name="reels"
    )
    video = models.FileField(upload_to="reels/")
    caption = models.TextField(blank=True)
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created"]

    def __str__(self):
        return f"Reel by {self.user.user.username}"

    def like_count(self):
        return self.reel_likes.count()

    def comment_count(self):
        return self.reel_comments.count()


class PostLike(models.Model):
    user = models.ForeignKey(Profile, on_delete=models.CASCADE, related_name="post_likes")
    post = models.ForeignKey(Post, on_delete=models.CASCADE, related_name="post_likes")
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("user", "post")

    def __str__(self):
        return f"{self.user.user.username} likes Post #{self.post.id}"


class ReelLike(models.Model):
    user = models.ForeignKey(Profile, on_delete=models.CASCADE, related_name="reel_likes")
    reel = models.ForeignKey(Reel, on_delete=models.CASCADE, related_name="reel_likes")
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("user", "reel")

    def __str__(self):
        return f"{self.user.user.username} likes Reel #{self.reel.id}"


class PostComment(models.Model):
    user = models.ForeignKey(Profile, on_delete=models.CASCADE, related_name="post_comments_made")
    post = models.ForeignKey(Post, on_delete=models.CASCADE, related_name="post_comments")
    text = models.TextField()
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created"]

    def __str__(self):
        return f"{self.user.user.username} on Post #{self.post.id}"


class PostSubComment(models.Model):
    user = models.ForeignKey(Profile, on_delete=models.CASCADE, related_name="post_sub_comments_made")
    comment = models.ForeignKey(PostComment, on_delete=models.CASCADE, related_name="sub_comments")
    text = models.TextField()
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created"]

    def __str__(self):
        return f"{self.user.user.username} replied to comment #{self.comment.id}"


class ReelComment(models.Model):
    user = models.ForeignKey(Profile, on_delete=models.CASCADE, related_name="reel_comments_made")
    reel = models.ForeignKey(Reel, on_delete=models.CASCADE, related_name="reel_comments")
    text = models.TextField()
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created"]

    def __str__(self):
        return f"{self.user.user.username} on Reel #{self.reel.id}"


class ReelSubComment(models.Model):
    user = models.ForeignKey(Profile, on_delete=models.CASCADE, related_name="reel_sub_comments_made")
    comment = models.ForeignKey(ReelComment, on_delete=models.CASCADE, related_name="sub_comments")
    text = models.TextField()
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created"]

    def __str__(self):
        return f"{self.user.user.username} replied to reel comment #{self.comment.id}"


class Follow(models.Model):
    follower = models.ForeignKey(
        Profile,
        on_delete=models.CASCADE,
        related_name="following_set"
    )
    following = models.ForeignKey(
        Profile,
        on_delete=models.CASCADE,
        related_name="followers_set"
    )
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("follower", "following")
        ordering = ["-created"]

    def __str__(self):
        return f"{self.follower.user.username} → {self.following.user.username}"


class Message(models.Model):
    sender = models.ForeignKey(
        Profile,
        on_delete=models.CASCADE,
        related_name="sent_messages"
    )
    receiver = models.ForeignKey(
        Profile,
        on_delete=models.CASCADE,
        related_name="received_messages"
    )
    body = models.TextField()
    created = models.DateTimeField(auto_now_add=True)
    is_read = models.BooleanField(default=False)

    class Meta:
        ordering = ["created"]

    def __str__(self):
        return f"{self.sender.user.username} → {self.receiver.user.username}: {self.body[:30]}"