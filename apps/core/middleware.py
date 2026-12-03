import os


class ServerlessSetupCheckMiddleware:
    """On Vercel without DATABASE_URL, explain the missing setup instead of crashing on SQLite."""

    def __init__(self, get_response):
        self.get_response = get_response
        from django.conf import settings

        self.missing = bool(os.environ.get("VERCEL")) and not getattr(settings, "DATABASE_URL", "")

    def __call__(self, request):
        if request.path.rstrip("/") == "/healthz":
            # Answer diagnostics before sessions, auth and URL routing (they may be what's failing)
            from .health import healthz

            return healthz(request)
        if self.missing and not request.path.startswith("/static/"):
            from django.http import HttpResponse

            return HttpResponse(
                "<!doctype html><meta name=viewport content='width=device-width,initial-scale=1'>"
                "<title>COZY setup</title><body style='font-family:Georgia,serif;background:#FBF7F2;color:#2B2B2B;"
                "max-width:640px;margin:10vh auto;padding:0 20px;line-height:1.6'>"
                "<h1 style='font-weight:600'>COZY is deployed &mdash; one step left</h1>"
                "<p>The site isn't connected to a database yet. In Vercel, open <b>Settings &rarr; Environment "
                "Variables</b>, add <code>DATABASE_URL</code> (for example "
                "<code>mysql://user:password@host:4000/cozy?ssl-mode=REQUIRED</code>), then redeploy.</p>"
                "<p>Run <code>python manage.py migrate</code> against that database from your computer first. "
                "The full steps are in <code>docs/DEPLOY_VERCEL.md</code>.</p>",
                status=503,
            )
        return self.get_response(request)
