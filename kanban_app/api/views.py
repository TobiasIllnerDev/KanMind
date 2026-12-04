from django.db.models import Q
from rest_framework.authentication import TokenAuthentication
from rest_framework.generics import ListCreateAPIView, RetrieveUpdateDestroyAPIView
from rest_framework.permissions import IsAuthenticated

from ..models import Board
from .permissions import IsBoardOwnerOrMember
from .serializers import (
    BoardDetailSerializer,
    BoardSerializer,
    BoardUpdateSerializer,
)


class BoardListView(ListCreateAPIView):
    """List accessible boards and create boards for the current user."""

    authentication_classes = [TokenAuthentication]
    permission_classes = [IsAuthenticated]
    serializer_class = BoardSerializer
    queryset = Board.objects.all()

    def get_queryset(self):
        """Include owned boards and memberships without duplicate results."""
        user = self.request.user
        return Board.objects.filter(
            Q(owner=user) | Q(members=user)
        ).distinct().prefetch_related("members").order_by("id")

    def perform_create(self, serializer):
        """Set ownership from the token, never from client input."""
        serializer.save(owner=self.request.user)


class BoardDetailView(RetrieveUpdateDestroyAPIView):
    """Retrieve/update accessible boards and allow owners to delete them."""

    authentication_classes = [TokenAuthentication]
    permission_classes = [IsAuthenticated, IsBoardOwnerOrMember]
    serializer_class = BoardDetailSerializer
    queryset = Board.objects.select_related("owner").prefetch_related("members")
    lookup_url_kwarg = "board_id"
    http_method_names = ["get", "patch", "delete", "head", "options"]

    def get_serializer_class(self):
        """Use the documented response shape for each request method."""
        if self.request.method == "PATCH":
            return BoardUpdateSerializer
        return BoardDetailSerializer
