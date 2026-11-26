from django.core.exceptions import PermissionDenied


def is_article_owner(user, article):
    if not user or not user.is_authenticated:
        return False

    if user.is_superuser or user.is_staff:
        return True

    return article.author_id == user.id


def user_can_edit_article(
    user,
    article,
):

    if user.is_superuser:
        return True

    return article.author_id == user.id


def user_can_delete_article(
    user,
    article,
):

    return user_can_edit_article(
        user,
        article,
    )


def require_article_owner(
    user,
    article,
):

    if not user_can_edit_article(
        user,
        article,
    ):
        raise PermissionDenied


def is_comment_owner(user, comment):
    if not user or not user.is_authenticated:
        return False

    if user.is_superuser or user.is_staff:
        return True

    return comment.author_id == user.id


def require_comment_owner(user, comment):
    if not comment.author_id == user.id:
        raise PermissionDenied