from rest_framework import serializers

from questions.models import Language, Question, QuestionCategory, Submission, Tag, TestResult


class LanguageSerializer(serializers.ModelSerializer):
    class Meta:
        model = Language
        fields = ["id", "name", "slug", "code"]


class TagSerializer(serializers.ModelSerializer):
    class Meta:
        model = Tag
        fields = ["id", "name", "slug"]


class QuestionCategorySerializer(serializers.ModelSerializer):
    parent_slug = serializers.SlugRelatedField(
        source="parent",
        slug_field="slug",
        read_only=True,
        allow_null=True,
    )
    full_path = serializers.CharField(read_only=True)

    class Meta:
        model = QuestionCategory
        fields = ["id", "name", "slug", "parent_slug", "full_path"]


class QuestionListSerializer(serializers.ModelSerializer):
    language = LanguageSerializer(read_only=True)
    category = QuestionCategorySerializer(read_only=True)
    tags = TagSerializer(many=True, read_only=True)
    user_status = serializers.SerializerMethodField()
    best_score = serializers.SerializerMethodField()

    class Meta:
        model = Question
        fields = [
            "id",
            "title",
            "slug",
            "difficulty",
            "category",
            "language",
            "tags",
            "is_featured",
            "user_status",
            "best_score",
        ]

    def get_user_status(self, obj):
        if not self.context["request"].user.is_authenticated:
            return "not_attempted"
        if getattr(obj, "has_solved", False):
            return "solved"
        if getattr(obj, "has_attempted", False):
            return "attempted"
        return "not_attempted"

    def get_best_score(self, obj):
        user = self.context["request"].user
        if not user.is_authenticated:
            return None
        return (
            obj.submissions.filter(user=user)
            .order_by("-final_score")
            .values_list("final_score", flat=True)
            .first()
        )


class TestResultSerializer(serializers.ModelSerializer):
    class Meta:
        model = TestResult
        fields = [
            "id",
            "test_order",
            "status",
            "passed",
            "actual_output",
            "error_type",
            "error_message",
            "execution_time",
        ]


class SubmissionSerializer(serializers.ModelSerializer):
    test_results = serializers.SerializerMethodField()
    question_slug = serializers.CharField(source="question.slug", read_only=True)

    class Meta:
        model = Submission
        fields = [
            "id",
            "question_slug",
            "status",
            "automatic_score",
            "manual_score",
            "final_score",
            "passed_tests_count",
            "failed_tests_count",
            "total_tests_count",
            "created_at",
            "started_at",
            "finished_at",
            "execution_time",
            "error_type",
            "error_message",
            "manual_feedback",
            "code",
            "test_results",
        ]
        read_only_fields = [field for field in fields if field != "code"]

    def get_test_results(self, obj):
        # The API must never disclose hidden test outcomes or their outputs.
        results = getattr(obj, "public_test_results", None)
        if results is None:
            results = obj.test_results.filter(test_case__is_hidden=False)
        return TestResultSerializer(
            results,
            many=True,
            context=self.context,
        ).data


class SubmissionCreateSerializer(serializers.Serializer):
    code = serializers.CharField(allow_blank=True)


class QuestionDetailSerializer(QuestionListSerializer):
    description = serializers.SerializerMethodField()

    class Meta(QuestionListSerializer.Meta):
        fields = QuestionListSerializer.Meta.fields + [
            "description",
            "evaluation_type",
            "evaluator",
        ]

    def get_description(self, obj):
        from questions.services.markdown import render_question_markdown

        return render_question_markdown(obj.description)
