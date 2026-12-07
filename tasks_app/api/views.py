from rest_framework.authentication import TokenAuthentication
from rest_framework.generics import CreateAPIView, ListAPIView
from rest_framework.permissions import IsAuthenticated

from tasks_app.models import Task
from .serializers import TaskCreateSerializer


class TaskCreateView(CreateAPIView):
    """Create tasks for authenticated board members."""

    authentication_classes = [TokenAuthentication]
    permission_classes = [IsAuthenticated]
    serializer_class = TaskCreateSerializer
    queryset = Task.objects.all()


class AssignedTaskListView(ListAPIView):
    """List tasks assigned to the authenticated user."""

    authentication_classes = [TokenAuthentication]
    permission_classes = [IsAuthenticated]
    serializer_class = TaskCreateSerializer
    queryset = Task.objects.all()
    pagination_class = None

    def get_queryset(self):
        """Restrict results to the current assignee."""
        return self.queryset.filter(assignee=self.request.user).select_related(
            "board", "assignee", "reviewer"
        ).order_by("id")


class ReviewingTaskListView(ListAPIView):
    """List tasks the authenticated user is assigned to review."""

    authentication_classes = [TokenAuthentication]
    permission_classes = [IsAuthenticated]
    serializer_class = TaskCreateSerializer
    queryset = Task.objects.all()
    pagination_class = None

    def get_queryset(self):
        """Restrict results to the current reviewer across all statuses."""
        return self.queryset.filter(reviewer=self.request.user).select_related(
            "board", "assignee", "reviewer"
        ).order_by("id")
