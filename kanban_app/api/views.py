from django.db.models import Q
from rest_framework.authentication import TokenAuthentication
from rest_framework.generics import ListCreateAPIView, RetrieveAPIView
from rest_framework.permissions import IsAuthenticated

from ..models import Board
from .permissions import IsBoardOwnerOrMember
from .serializers import BoardDetailSerializer, BoardSerializer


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


class BoardDetailView(RetrieveAPIView):
    """Retrieve board details, distinguishing forbidden from missing boards."""

    authentication_classes = [TokenAuthentication]
    permission_classes = [IsAuthenticated, IsBoardOwnerOrMember]
    serializer_class = BoardDetailSerializer
    queryset = Board.objects.prefetch_related("members")
    lookup_url_kwarg = "board_id"
