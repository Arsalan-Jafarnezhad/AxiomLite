
from __future__ import annotations

from typing import Any, ClassVar

from django.contrib.auth import get_user_model
from django.db import models

from weblog.models import (
    Article,
    ArticleSEO,
    ArticleView,
    Category,
    Comment,
    Media,
    Reaction,
    Series,
    Tag,
)

User = get_user_model()


class FactoryMeta(type):
    """Make calling a factory equivalent to calling its create method."""

    def __call__(cls, **kwargs: Any) -> models.Model:
        return cls.create(**kwargs)


class ModelFactory(metaclass=FactoryMeta):
    """Lightweight Django model factory without external dependencies."""

    _sequence: ClassVar[int] = 0
    _post_generation_fields: ClassVar[tuple[str, ...]] = ()
    _transient_fields: ClassVar[tuple[str, ...]] = ()

    class Meta:
        model: type[models.Model]

    @classmethod
    def _next_sequence(cls) -> int:
        sequence = cls._sequence
        cls._sequence += 1
        return sequence

    @classmethod
    def reset_sequence(cls, value: int = 0) -> None:
        cls._sequence = value

    @classmethod
    def _defaults(
        cls,
        strategy: str,
        provided: dict[str, Any],
    ) -> dict[str, Any]:
        return {}

    @classmethod
    def _after_build(
        cls,
        instance: models.Model,
        options: dict[str, Any],
        strategy: str,
    ) -> None:
        pass

    @classmethod
    def _after_create(
        cls,
        instance: models.Model,
        options: dict[str, Any],
    ) -> None:
        pass

    @classmethod
    def _prepare(
        cls,
        strategy: str,
        **kwargs: Any,
    ) -> tuple[models.Model, dict[str, Any]]:
        model_kwargs = dict(kwargs)
        options: dict[str, Any] = {}

        for field in (
            *cls._post_generation_fields,
            *cls._transient_fields,
        ):
            if field in model_kwargs:
                options[field] = model_kwargs.pop(field)

        values = cls._defaults(strategy, model_kwargs)
        values.update(model_kwargs)

        instance = cls.Meta.model(**values)

        cls._after_build(instance, options, strategy)

        return instance, options

    @classmethod
    def build(cls, **kwargs: Any) -> models.Model:
        """Build an unsaved model instance."""
        instance, _ = cls._prepare("build", **kwargs)
        return instance

    @classmethod
    def create(cls, **kwargs: Any) -> models.Model:
        """Build and save a model instance."""
        instance, options = cls._prepare("create", **kwargs)

        instance.save()

        cls._after_create(instance, options)

        return instance

    @classmethod
    def build_batch(
        cls,
        size: int,
        **kwargs: Any,
    ) -> list[models.Model]:
        """Build multiple unsaved instances."""
        if size < 0:
            raise ValueError("Batch size cannot be negative.")

        return [
            cls.build(**kwargs)
            for _ in range(size)
        ]

    @classmethod
    def create_batch(
        cls,
        size: int,
        **kwargs: Any,
    ) -> list[models.Model]:
        """Create multiple saved instances."""
        if size < 0:
            raise ValueError("Batch size cannot be negative.")

        return [
            cls.create(**kwargs)
            for _ in range(size)
        ]


class UserFactory(ModelFactory):

    class Meta:
        model = User

    _transient_fields = ("password",)

    @classmethod
    def _defaults(
        cls,
        strategy: str,
        provided: dict[str, Any],
    ) -> dict[str, Any]:
        username = provided.get("username")

        if username is None:
            username = f"user{cls._next_sequence()}"

        return {
            "username": username,
            "email": provided.get(
                "email",
                f"{username}@example.com",
            ),
        }

    @classmethod
    def _after_build(
        cls,
        instance: User,
        options: dict[str, Any],
        strategy: str,
    ) -> None:
        password = options.get("password", "password123")
        instance.set_password(password)


class CategoryFactory(ModelFactory):

    class Meta:
        model = Category

    @classmethod
    def _defaults(
        cls,
        strategy: str,
        provided: dict[str, Any],
    ) -> dict[str, Any]:
        name = provided.get("name")

        if name is None:
            name = f"Category {cls._next_sequence()}"

        return {
            "name": name,
            "slug": provided.get(
                "slug",
                name.lower().replace(" ", "-"),
            ),
        }


class TagFactory(ModelFactory):

    class Meta:
        model = Tag

    @classmethod
    def _defaults(
        cls,
        strategy: str,
        provided: dict[str, Any],
    ) -> dict[str, Any]:
        name = provided.get("name")

        if name is None:
            name = f"Tag {cls._next_sequence()}"

        return {
            "name": name,
            "slug": provided.get(
                "slug",
                name.lower().replace(" ", "-"),
            ),
        }


class SeriesFactory(ModelFactory):

    class Meta:
        model = Series

    @classmethod
    def _defaults(
        cls,
        strategy: str,
        provided: dict[str, Any],
    ) -> dict[str, Any]:
        title = provided.get("title")

        if title is None:
            title = f"Series {cls._next_sequence()}"

        return {
            "title": title,
            "slug": provided.get(
                "slug",
                title.lower().replace(" ", "-"),
            ),
        }


class ArticleFactory(ModelFactory):

    class Meta:
        model = Article

    _post_generation_fields = ("tags",)

    @classmethod
    def _defaults(
        cls,
        strategy: str,
        provided: dict[str, Any],
    ) -> dict[str, Any]:
        related = UserFactory, CategoryFactory, SeriesFactory

        relationships = ("author", "category", "series")

        defaults = {}

        for field, factory_class in zip(relationships, related):
            if field not in provided:
                create_related = (
                    factory_class.create
                    if strategy == "create"
                    else factory_class.build
                )

                defaults[field] = create_related()

        return {
            **defaults,
            "title": f"Article {cls._next_sequence()}",
            "subtitle": "Article subtitle",
            "summary": "Article summary",
            "content": (
                "This is article content. "
                "It contains enough words "
                "for testing reading time."
            ),
            "status": Article.Status.PUBLISHED,
            "visibility": Article.Visibility.PUBLIC,
        }

    @classmethod
    def _after_create(
        cls,
        instance: Article,
        options: dict[str, Any],
    ) -> None:
        tags = options.get("tags")

        if tags:
            instance.tags.add(*tags)


class CommentFactory(ModelFactory):

    class Meta:
        model = Comment

    @classmethod
    def _defaults(
        cls,
        strategy: str,
        provided: dict[str, Any],
    ) -> dict[str, Any]:
        create_related = strategy == "create"

        return {
            **(
                {}
                if "article" in provided
                else {
                    "article": (
                        ArticleFactory.create()
                        if create_related
                        else ArticleFactory.build()
                    )
                }
            ),
            **(
                {}
                if "author" in provided
                else {
                    "author": (
                        UserFactory.create()
                        if create_related
                        else UserFactory.build()
                    )
                }
            ),
            "body": "This is a test comment.",
            "status": Comment.Status.APPROVED,
        }


class ArticleViewFactory(ModelFactory):

    class Meta:
        model = ArticleView

    @classmethod
    def _defaults(
        cls,
        strategy: str,
        provided: dict[str, Any],
    ) -> dict[str, Any]:
        create_related = strategy == "create"

        defaults = {}

        if "article" not in provided:
            defaults["article"] = (
                ArticleFactory.create()
                if create_related
                else ArticleFactory.build()
            )

        if "user" not in provided:
            defaults["user"] = (
                UserFactory.create()
                if create_related
                else UserFactory.build()
            )

        return {
            **defaults,
            "ip_address": "127.0.0.1",
        }


class ArticleSEOFactory(ModelFactory):

    class Meta:
        model = ArticleSEO

    @classmethod
    def _defaults(
        cls,
        strategy: str,
        provided: dict[str, Any],
    ) -> dict[str, Any]:
        create_related = strategy == "create"

        return {
            **(
                {}
                if "article" in provided
                else {
                    "article": (
                        ArticleFactory.create()
                        if create_related
                        else ArticleFactory.build()
                    )
                }
            ),
            "meta_title": "SEO title",
            "meta_description": "SEO description",
            "canonical_url": "https://example.com/article/",
        }


class MediaFactory(ModelFactory):

    class Meta:
        model = Media

    @classmethod
    def _defaults(
        cls,
        strategy: str,
        provided: dict[str, Any],
    ) -> dict[str, Any]:
        create_related = strategy == "create"

        return {
            **(
                {}
                if "article" in provided
                else {
                    "article": (
                        ArticleFactory.create()
                        if create_related
                        else ArticleFactory.build()
                    )
                }
            ),
            "title": "Media title",
            "file": "test/image.jpg",
        }


class ReactionFactory(ModelFactory):

    class Meta:
        model = Reaction

    @classmethod
    def _defaults(
        cls,
        strategy: str,
        provided: dict[str, Any],
    ) -> dict[str, Any]:
        create_related = strategy == "create"

        defaults = {}

        if "article" not in provided:
            defaults["article"] = (
                ArticleFactory.create()
                if create_related
                else ArticleFactory.build()
            )

        if "user" not in provided:
            defaults["user"] = (
                UserFactory.create()
                if create_related
                else UserFactory.build()
            )

        return {
            **defaults,
            "emoji": "👍",
        }
