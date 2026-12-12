from django.urls import path

from apps.messaging.views import (
    ConversationListView,
    ConversationMessagesView,
    ConversationReadView,
    ConversationView,
    UnreadCountView,
)

urlpatterns = [
    path("conversations/", ConversationListView.as_view(), name="conversation-list"),
    # str y no uuid: un identificador mal formado debe llegar a la vista y dar su 404
    path(
        "conversations/<str:conversation_id>/",
        ConversationView.as_view(),
        name="conversation",
    ),
    path(
        "conversations/<str:conversation_id>/messages/",
        ConversationMessagesView.as_view(),
        name="conversation-messages",
    ),
    path(
        "conversations/<str:conversation_id>/read/",
        ConversationReadView.as_view(),
        name="conversation-read",
    ),
    path("me/unread-conversations/", UnreadCountView.as_view(), name="unread-count"),
]
