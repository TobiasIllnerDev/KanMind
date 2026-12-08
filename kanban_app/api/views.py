from django.contrib.auth import get_user_model
from django.db.models import Q
from django.shortcuts import get_object_or_404
from rest_framework.authentication import TokenAuthentication
from rest_framework.generics import (
    ListCreateAPIView,
    RetrieveUpdateDestroyAPIView,
)
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from ..models import Board
from .permissions import IsBoardOwnerOrMember
from .serializers import (
    BoardDetailSerializer,
    BoardMemberSerializer,
    BoardSerializer,
    BoardUpdateSerializer,
    EmailCheckSerializer,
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
        return (
            Board.objects.filter(Q(owner=user) | Q(members=user))
            .distinct()
            .prefetch_related("members")
            .order_by("id")
        )

    def perform_create(self, serializer):
        """Set ownership from the token, never from client input."""
        serializer.save(owner=self.request.user)


class BoardDetailView(RetrieveUpdateDestroyAPIView):
    """Retrieve/update accessible boards and allow owners to delete them."""

    authentication_classes = [TokenAuthentication]
    permission_classes = [IsAuthenticated, IsBoardOwnerOrMember]
    serializer_class = BoardDetailSerializer
    queryset = Board.objects.select_related("owner").prefetch_related(
        "members"
    )
    lookup_url_kwarg = "board_id"
    http_method_names = ["get", "patch", "delete", "head", "options"]

    def get_serializer_class(self):
        """Use the documented response shape for each request method."""
        if self.request.method == "PATCH":
            return BoardUpdateSerializer
        return BoardDetailSerializer


class EmailCheckView(APIView):
    """Look up a registered user by a validated email query parameter."""

    authentication_classes = [TokenAuthentication]
    permission_classes = [IsAuthenticated]

    def get(self, request):
        """
        Return public user fields or the documented validation/not-
        found error.
        """
        serializer = EmailCheckSerializer(data=request.query_params)
        serializer.is_valid(raise_exception=True)
        user = get_object_or_404(
            get_user_model(), email=serializer.validated_data["email"]
        )
        return Response(BoardMemberSerializer(user).data)
