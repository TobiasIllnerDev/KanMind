from django.db.models import Q
from rest_framework.authentication import TokenAuthentication
from rest_framework.generics import ListAPIView
from rest_framework.permissions import IsAuthenticated

from ..models import Board
from .serializers import BoardSerializer


class BoardListView(ListAPIView):
    """List boards owned by the current user or shared with them."""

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
