from rest_framework.authentication import TokenAuthentication
from rest_framework.generics import CreateAPIView
from rest_framework.permissions import IsAuthenticated

from tasks_app.models import Task
from .serializers import TaskCreateSerializer


class TaskCreateView(CreateAPIView):
    """Create tasks for authenticated board members."""

    authentication_classes = [TokenAuthentication]
    permission_classes = [IsAuthenticated]
    serializer_class = TaskCreateSerializer
    queryset = Task.objects.all()
