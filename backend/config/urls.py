from django.conf import settings
from django.http import FileResponse, Http404
from django.urls import include, path, re_path


def spa(request):
    """Serve the built React app; client-side routes (/help, refresh on any
    page) all land here. API paths are matched before this catch-all."""
    index = settings.FRONTEND_DIST / "index.html"
    if not index.exists():
        raise Http404("Frontend build not found. Run `npm run build` in frontend/.")
    return FileResponse(open(index, "rb"), content_type="text/html")


urlpatterns = [
    path("api/", include("desk.urls")),
    re_path(r"^(?!api/).*$", spa),
]
