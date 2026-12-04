from django.urls import path

from .views import AssignedTaskListView, TaskCreateView


urlpatterns = [
    path("tasks/assigned-to-me/", AssignedTaskListView.as_view(),
         name="assigned-task-list"),
    path("tasks/", TaskCreateView.as_view(), name="task-create"),
]
