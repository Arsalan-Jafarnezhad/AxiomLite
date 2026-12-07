"""Serializers for authenticated and public profile representations."""

from rest_framework import serializers

from accounts.models import Profile


class ProfileSerializer(serializers.ModelSerializer):
    """Serialize the authenticated user's profile and progression state."""

    avatar_url = serializers.CharField(read_only=True)
    name = serializers.CharField(read_only=True)
    role = serializers.CharField(source="user.role.name", read_only=True)
    role_slug = serializers.CharField(source="user.role.slug", read_only=True)
    is_official = serializers.BooleanField(source="user.is_official", read_only=True)
    rank = serializers.SerializerMethodField()
    next_rank = serializers.SerializerMethodField()
    completion_percent = serializers.IntegerField(read_only=True)
    current_points = serializers.IntegerField(read_only=True)
    needed_points = serializers.IntegerField(read_only=True)
    level_points = serializers.IntegerField(read_only=True)
    progress_percent = serializers.FloatField(read_only=True)
    missing_profile_items = serializers.ListField(read_only=True)

    class Meta:
        model = Profile
        fields = [
            "public_id",
            "display_name",
            "biography",
            "avatar",
            "avatar_url",
            "points",
            "level",
            "is_private",
            "name",
            "role",
            "role_slug",
            "is_official",
            "rank",
            "next_rank",
            "completion_percent",
            "current_points",
            "needed_points",
            "level_points",
            "progress_percent",
            "missing_profile_items",
        ]
        read_only_fields = [
            "public_id",
            "avatar_url",
            "points",
            "level",
            "name",
            "role",
            "role_slug",
            "is_official",
            "rank",
            "next_rank",
            "completion_percent",
            "current_points",
            "needed_points",
            "level_points",
            "progress_percent",
            "missing_profile_items",
        ]

    @staticmethod
    def _serialize_rank(rank):
        """Return stable, public progression metadata for a rank."""
        if rank is None:
            return None
        return {
            "name": rank.name,
            "activation_level": rank.activation_level,
            "priority": rank.priority,
        }

    def get_rank(self, obj):
        return self._serialize_rank(obj.rank)

    def get_next_rank(self, obj):
        return self._serialize_rank(obj.next_rank)


class PublicProfileSerializer(serializers.ModelSerializer):
    """Serialize information intended for public profile pages."""

    username = serializers.CharField(source="user.username", read_only=True)
    name = serializers.CharField(read_only=True)
    avatar_url = serializers.CharField(read_only=True)
    is_official = serializers.BooleanField(source="user.is_official", read_only=True)
    rank = serializers.SerializerMethodField()

    class Meta:
        model = Profile
        fields = [
            "public_id",
            "username",
            "name",
            "avatar_url",
            "biography",
            "points",
            "level",
            "is_official",
            "rank",
        ]
        read_only_fields = fields

    def get_rank(self, obj):
        return ProfileSerializer._serialize_rank(obj.rank)

    def to_representation(self, instance):
        """Hide private profile information from other visitors."""
        data = super().to_representation(instance)

        request = self.context.get("request")
        request_user = getattr(request, "user", None)

        if instance.is_private and request_user != instance.user:
            data.pop("biography", None)
            data.pop("points", None)
            data.pop("level", None)
            data.pop("rank", None)

        return data
