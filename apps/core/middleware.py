from django.conf import settings
from django.utils import translation


class AdminEnglishMiddleware:
    """Admin paneli İngilizce, sitenin geri kalanı LANGUAGE_CODE (Türkçe)."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        admin_path = "/" + settings.ADMIN_URL.lstrip("/")
        language = "en" if request.path.startswith(admin_path) else settings.LANGUAGE_CODE
        with translation.override(language):
            request.LANGUAGE_CODE = language
            response = self.get_response(request)
            if hasattr(response, "render") and not response.is_rendered:
                response.render()
            return response
