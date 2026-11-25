from django import template

from ..services.budget import fmt_minutes

register = template.Library()


@register.filter
def minutes(value):
    """90 -> '1 h 30 min'"""
    return fmt_minutes(value or 0)


@register.filter
def clock(value):
    """Minutes since midnight -> 'HH:MM'"""
    value = int(round(value)) % (24 * 60)
    return f"{value // 60:02d}:{value % 60:02d}"


@register.filter
def pct(value):
    return f"{round((value or 0) * 100)} %"


@register.filter
def bar_width(value):
    """Utilisation (0..1+) -> width 0..100 for progress bars."""
    return max(0, min(100, round((value or 0) * 100)))
