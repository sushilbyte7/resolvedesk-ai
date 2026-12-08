from django.urls import path
from . import views

urlpatterns = [
    path("health/", views.health),
    path("auth/login/", views.auth_login),
    path("auth/logout/", views.auth_logout),
    path("auth/me/", views.auth_me),
    path("agents/", views.agents),
    path("tickets/", views.tickets),
    path("tickets/<int:pk>/", views.ticket_detail),
    path("tickets/<int:pk>/reply/", views.ticket_reply),
    path("tickets/<int:pk>/note/", views.ticket_note),
    path("tickets/<int:pk>/resolve/", views.ticket_resolve),
    path("tickets/<int:pk>/reopen/", views.ticket_reopen),
    path("tickets/<int:pk>/assign/", views.ticket_assign),
    path("tickets/<int:pk>/suggestion/", views.ticket_suggestion),
    path("tickets/<int:pk>/similar/", views.ticket_similar),
    path("macros/", views.macros),
    path("macros/<int:pk>/", views.macro_detail),
    path("analytics/", views.analytics),
    path("kb/", views.kb_list),
    path("kb/create/", views.kb_create),
    path("kb/<int:pk>/", views.kb_article),
    path("eval/latest/", views.eval_latest),
    path("eval/run/", views.eval_run),
    # Public customer side: ask / settle / own-ticket view / CSAT only.
    path("customer/ask/", views.customer_ask),
    path("customer/ask/<int:pk>/settle/", views.customer_ask_settle),
    path("customer/tickets/<int:pk>/", views.customer_ticket),
    path("customer/tickets/<int:pk>/csat/", views.customer_csat),
]
