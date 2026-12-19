from django import template

from ..models import StoryCard

register = template.Library()


@register.inclusion_tag("components/story_cards.html")
def story_row():
    """Story cards row: reads the DB itself, so it does not depend on the view's context."""
    cards = StoryCard.objects.filter(is_active=True).exclude(image="").select_related("category")[:20]
    return {"story_cards": cards}
