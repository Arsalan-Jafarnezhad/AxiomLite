from django.db.models import Prefetch
from django.shortcuts import get_object_or_404
from rest_framework import generics, permissions
from rest_framework.response import Response

from questions.api.serializers import (
    QuestionDetailSerializer,
    QuestionListSerializer,
    SubmissionCreateSerializer,
    SubmissionSerializer,
)
from questions.models import Question, QuestionCategory, Submission, TestResult
from questions.selectors.questions import annotate_user_status, published_questions
from questions.services.submission import create_submission


class QuestionListAPIView(generics.ListAPIView):
    permission_classes = [permissions.AllowAny]
    serializer_class = QuestionListSerializer

    def get_queryset(self):
        queryset = annotate_user_status(published_questions(), self.request.user)
        query = self.request.query_params.get("q")
        difficulty = self.request.query_params.get("difficulty")
        category = self.request.query_params.get("category")
        language = self.request.query_params.get("language")
        tag = self.request.query_params.get("tag")

        if query:
            queryset = queryset.search(query)
        if difficulty:
            queryset = queryset.filter(difficulty=difficulty)
        if language:
            queryset = queryset.filter(language__slug=language)
        if tag:
            queryset = queryset.filter(tags__slug=tag)
        if category:
            selected_category = QuestionCategory.objects.filter(
                slug=category,
                is_active=True,
            ).first()
            if selected_category:
                queryset = queryset.filter(
                    category__in=selected_category.get_descendants(include_self=True),
                )
            else:
                queryset = queryset.none()

        return queryset


class QuestionDetailAPIView(generics.RetrieveAPIView):
    permission_classes = [permissions.AllowAny]
    serializer_class = QuestionDetailSerializer
    lookup_field = "slug"
    queryset = published_questions()


class QuestionSubmissionCreateAPIView(generics.CreateAPIView):
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = SubmissionCreateSerializer

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        question = get_object_or_404(
            Question.objects.published(),
            slug=kwargs["slug"],
        )
        submission = create_submission(
            user=request.user,
            question=question,
            code=serializer.validated_data["code"],
        )
        return Response(
            SubmissionSerializer(
                submission,
                context={"request": request},
            ).data,
            status=201,
        )


class SubmissionListAPIView(generics.ListAPIView):
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = SubmissionSerializer

    def get_queryset(self):
        public_results = TestResult.objects.filter(
            test_case__is_hidden=False,
        ).select_related("test_case")
        return (
            Submission.objects.filter(user=self.request.user)
            .select_related("question", "language")
            .prefetch_related(
                Prefetch(
                    "test_results",
                    queryset=public_results,
                    to_attr="public_test_results",
                )
            )
        )


class SubmissionDetailAPIView(generics.RetrieveAPIView):
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = SubmissionSerializer

    def get_queryset(self):
        public_results = TestResult.objects.filter(
            test_case__is_hidden=False,
        ).select_related("test_case")
        return (
            Submission.objects.filter(user=self.request.user)
            .select_related("question", "language")
            .prefetch_related(
                Prefetch(
                    "test_results",
                    queryset=public_results,
                    to_attr="public_test_results",
                )
            )
        )
