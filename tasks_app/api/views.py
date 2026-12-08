from django.shortcuts import get_object_or_404
from rest_framework import serializers
from rest_framework.authentication import TokenAuthentication
from rest_framework.generics import (
    CreateAPIView,
    DestroyAPIView,
    ListAPIView,
    ListCreateAPIView,
    UpdateAPIView,
)
from rest_framework.permissions import IsAuthenticated

from tasks_app.models import Comment, Task

from .permissions import (
    IsCommentAuthor,
    IsTaskBoardMember,
    IsTaskCreatorOrBoardOwner,
)
from .serializers import (
    CommentSerializer,
    TaskCreateSerializer,
    TaskUpdateSerializer,
)


class TaskCommentDeleteView(DestroyAPIView):
    """Delete a comment only as its author and under its actual task."""

    authentication_classes = [TokenAuthentication]
    permission_classes = [IsAuthenticated, IsCommentAuthor]
    serializer_class = CommentSerializer
    http_method_names = ["delete", "options"]
    lookup_url_kwarg = "comment_id"

    def get_queryset(self):
        """Validate IDs and scope the comment lookup to the URL task."""
        field = serializers.IntegerField(
            min_value=1, max_value=9223372036854775807
        )
        for key in ("task_id", "comment_id"):
            self.kwargs[key] = field.run_validation(self.kwargs[key])
        return Comment.objects.filter(task_id=self.kwargs["task_id"])


class TaskCommentListView(ListCreateAPIView):
    """List and create task comments for board members."""

    authentication_classes = [TokenAuthentication]
    permission_classes = [IsAuthenticated, IsTaskBoardMember]
    serializer_class = CommentSerializer
    pagination_class = None
    http_method_names = ["get", "post", "head", "options"]

    def get_task(self):
        """Resolve the parent and enforce membership for both operations."""
        task = get_object_or_404(
            Task.objects.select_related("board"), pk=self.kwargs["task_id"]
        )
        self.check_object_permissions(self.request, task)
        return task

    def get_queryset(self):
        """Check the parent task before exposing even an empty list."""
        task = self.get_task()
        return task.comments.select_related("author").order_by(
            "created_at", "id"
        )

    def create(self, request, *args, **kwargs):
        """Check task access before validating the request body."""
        self.task = self.get_task()
        return super().create(request, *args, **kwargs)

    def perform_create(self, serializer):
        """Bind the comment to the URL task and authenticated author."""
        serializer.save(task=self.task, author=self.request.user)


class TaskUpdateView(UpdateAPIView, DestroyAPIView):
    """Update tasks as a member or delete them as creator/board owner."""

    authentication_classes = [TokenAuthentication]
    permission_classes = [IsAuthenticated, IsTaskBoardMember]
    serializer_class = TaskUpdateSerializer
    queryset = Task.objects.select_related("board", "assignee", "reviewer")
    lookup_url_kwarg = "task_id"
    http_method_names = ["patch", "delete", "options"]

    def get_object(self):
        """Return 400 for malformed IDs and 404 for unknown valid IDs."""
        self.kwargs["task_id"] = serializers.IntegerField(
            min_value=1, max_value=9223372036854775807
        ).run_validation(self.kwargs["task_id"])
        return super().get_object()

    def get_permissions(self):
        """Apply the documented permission for each operation."""
        if self.request.method == "DELETE":
            return [IsAuthenticated(), IsTaskCreatorOrBoardOwner()]
        return super().get_permissions()


class TaskCreateView(CreateAPIView):
    """Create tasks for authenticated board members."""

    authentication_classes = [TokenAuthentication]
    permission_classes = [IsAuthenticated]
    serializer_class = TaskCreateSerializer
    queryset = Task.objects.all()

    def perform_create(self, serializer):
        """Record the authenticated creator without trusting client input."""
        serializer.save(creator=self.request.user)


class AssignedTaskListView(ListAPIView):
    """List tasks assigned to the authenticated user."""

    authentication_classes = [TokenAuthentication]
    permission_classes = [IsAuthenticated]
    serializer_class = TaskCreateSerializer
    queryset = Task.objects.all()
    pagination_class = None

    def get_queryset(self):
        """Restrict results to the current assignee."""
        return (
            self.queryset.filter(assignee=self.request.user)
            .select_related("board", "assignee", "reviewer")
            .order_by("id")
        )


class ReviewingTaskListView(ListAPIView):
    """List tasks the authenticated user is assigned to review."""

    authentication_classes = [TokenAuthentication]
    permission_classes = [IsAuthenticated]
    serializer_class = TaskCreateSerializer
    queryset = Task.objects.all()
    pagination_class = None

    def get_queryset(self):
        """Restrict results to the current reviewer across all statuses."""
        return (
            self.queryset.filter(reviewer=self.request.user)
            .select_related("board", "assignee", "reviewer")
            .order_by("id")
        )
