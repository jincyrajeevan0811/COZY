from django.http import Http404, HttpResponse, HttpResponseNotModified
from django.views.decorators.http import require_GET

from .models import StoredFile


@require_GET
def stored_file(request, name):
    etag_value = None
    meta = StoredFile.objects.filter(name=name).values("id", "size", "created_at").first()
    if not meta:
        raise Http404("File not found")
    etag_value = f'"{meta["id"]}-{meta["size"]}-{int(meta["created_at"].timestamp())}"'
    if request.headers.get("If-None-Match") == etag_value:
        return HttpResponseNotModified()
    obj = StoredFile.objects.only("content", "content_type").get(id=meta["id"])
    response = HttpResponse(bytes(obj.content), content_type=obj.content_type or "application/octet-stream")
    # File names never change once saved (Django adds a suffix for new uploads), so cache for a year;
    # s-maxage lets Vercel's CDN serve repeat requests without calling the database.
    response["Cache-Control"] = "public, max-age=31536000, s-maxage=31536000, immutable"
    response["ETag"] = etag_value
    response["X-Content-Type-Options"] = "nosniff"
    return response
