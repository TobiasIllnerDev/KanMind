from django.urls import path

from .views import (
    AssignedTaskListView, ReviewingTaskListView, TaskCreateView, TaskUpdateView,
)


urlpatterns = [
    path("tasks/<int:task_id>/", TaskUpdateView.as_view(), name="task-update"),
    path("tasks/reviewing/", ReviewingTaskListView.as_view(),
         name="reviewing-task-list"),
    path("tasks/assigned-to-me/", AssignedTaskListView.as_view(),
         name="assigned-task-list"),
    path("tasks/", TaskCreateView.as_view(), name="task-create"),
    path("tasks/<str:task_id>/", TaskUpdateView.as_view(), name="task-invalid-id"),
]
