from django.contrib.auth import get_user_model
from django.contrib.auth.models import AnonymousUser
from django.core.exceptions import ValidationError
from django.test import RequestFactory, TestCase

from questions.constants import Difficulty, QuestionStatus
from questions.models import Language, Question, QuestionCategory
from questions.views.public import QuestionListView


class QuestionCategoryTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            email="category-author@example.com",
            password="test-password",
        )
        self.language = Language.objects.create(
            name="Python",
            slug="python",
            code="python",
        )
        self.parent = QuestionCategory.objects.create(name="Programming")
        self.child = QuestionCategory.objects.create(
            name="Python",
            parent=self.parent,
        )

    def test_category_hierarchy_and_question_assignment(self):
        self.assertEqual(self.child.full_path, "Programming > Python")
        self.assertEqual(
            self.parent.get_descendants(include_self=True),
            [self.parent, self.child],
        )

        question = Question.objects.create(
            title="Hello Python",
            description="Print a greeting.",
            difficulty=Difficulty.VERY_EASY,
            category=self.child,
            language=self.language,
            created_by=self.user,
        )

        self.assertEqual(question.category, self.child)

    def test_category_cannot_be_its_own_ancestor(self):
        self.parent.parent = self.child
        with self.assertRaises(ValidationError):
            self.parent.full_clean()

    def test_parent_category_filter_includes_descendants(self):
        question = Question.objects.create(
            title="Nested category question",
            description="Question in a child category.",
            difficulty=Difficulty.EASY,
            category=self.child,
            language=self.language,
            created_by=self.user,
            status=QuestionStatus.PUBLISHED,
        )
        unrelated_category = QuestionCategory.objects.create(name="Databases")
        Question.objects.create(
            title="Unrelated question",
            description="Question in another category.",
            difficulty=Difficulty.EASY,
            category=unrelated_category,
            language=self.language,
            created_by=self.user,
            status=QuestionStatus.PUBLISHED,
        )

        view = QuestionListView()
        view.request = RequestFactory().get(
            "/questions/",
            {"category": self.parent.slug},
        )
        view.request.user = AnonymousUser()

        self.assertEqual(list(view.get_queryset()), [question])

    def test_difficulty_choices_have_exactly_five_levels(self):
        self.assertEqual(
            list(Difficulty.values),
            ["very_easy", "easy", "medium", "hard", "challenge"],
        )
