from django import template

from ..seo_html import render_inline, render_paragraphs

register = template.Library()


@register.filter
def seo_inline(value):
    """Tek paragraf içeriği: yalnızca <strong> <em> <mark> <a> <br> kalır."""
    return render_inline(value)


@register.filter
def seo_paragraphs(value):
    """Boş satırla ayrılmış metni <p> bloklarına çevirir (aynı etiket kısıtlamasıyla)."""
    return render_paragraphs(value)
