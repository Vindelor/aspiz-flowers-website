from django.conf import settings
from django.http import HttpResponsePermanentRedirect
from django.utils import translation


class CanonicalHostMiddleware:
    """
    SEO: tek bir ana alan adı (ör. https://www.aspizflowers.com).

    CANONICAL_REDIRECT_HOSTS içindeki bir host'a (ör. aspizflowers.com) gelen
    her istek, http/https fark etmeksizin TEK adımda 301 ile
    https://<CANONICAL_HOST><path>?<query> adresine yönlendirilir.
    Ana host'a http ile gelen istekleri SecurityMiddleware
    (SECURE_SSL_REDIRECT) zaten https'e 301 ile çeviriyor.

    Hedef adres sabit ayarlardan gelir, Host başlığından değil; yani sahte
    Host başlığıyla açık yönlendirme yapılamaz. Listede olmayan host'lar
    (localhost, iç sağlık kontrolleri vb.) hiç etkilenmez.

    SecurityMiddleware'den ÖNCE çalışmalı; aksi halde http://aspizflowers.com
    önce https://aspizflowers.com'a, sonra www'ya giderek iki adım olur.
    """

    def __init__(self, get_response):
        self.get_response = get_response
        self.canonical_host = settings.CANONICAL_HOST
        self.redirect_hosts = set(settings.CANONICAL_REDIRECT_HOSTS)

    def __call__(self, request):
        if self.canonical_host and self.redirect_hosts:
            # get_host() kullanılmıyor: ALLOWED_HOSTS dışı host'ta hata fırlatır.
            raw_host = request.META.get("HTTP_HOST", "").lower().rsplit(":", 1)[0]
            if raw_host in self.redirect_hosts:
                return HttpResponsePermanentRedirect(
                    f"https://{self.canonical_host}{request.get_full_path()}"
                )
        return self.get_response(request)


class AdminLanguageMiddleware:
    """
    The shop's LANGUAGE_CODE is Turkish (customer-facing pages, order status
    labels, etc. all need to stay Turkish for shoppers). But the admin who
    updates daily flower photos wants the /admin/ panel itself in English.

    Django doesn't support "different language per URL prefix" out of the
    box, so this middleware activates the "en" locale only for requests
    under /admin/, and the site's normal language everywhere else. This
    affects Django's own built-in admin strings (Add, Change, Delete,
    filters, etc.) — it does NOT translate our own custom text (e.g. order
    status choices like "Kargoda"), since those are literal strings we
    wrote, not translation-marked strings. Those are handled separately in
    each admin.py where it made sense.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    @staticmethod
    def _admin_prefix():
        # Follows ADMIN_URL from settings (it may be changed to hide the panel).
        return "/" + settings.ADMIN_URL.strip("/") + "/"

    def __call__(self, request):
        target_language = "en" if request.path.startswith(self._admin_prefix()) else settings.LANGUAGE_CODE
        translation.activate(target_language)
        request.LANGUAGE_CODE = target_language
        try:
            response = self.get_response(request)
        finally:
            translation.deactivate()
        return response
