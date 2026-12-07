from django.urls import path

from .views import AssignedTaskListView, ReviewingTaskListView, TaskCreateView


urlpatterns = [
    path("tasks/reviewing/", ReviewingTaskListView.as_view(),
         name="reviewing-task-list"),
    path("tasks/assigned-to-me/", AssignedTaskListView.as_view(),
         name="assigned-task-list"),
    path("tasks/", TaskCreateView.as_view(), name="task-create"),
]
