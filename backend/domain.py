"""Deterministic spending calculations and request state rules."""
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

CENT = Decimal('0.01')
TRANSITIONS = {'draft': {'submitted', 'cancelled'}, 'submitted': {'approved', 'rejected', 'cancelled'}}


def total_for(items):
    if not items:
        raise ValueError('At least one line item is required')
    total = Decimal('0')
    for item in items:
        try:
            quantity = Decimal(str(item['quantity']))
            price = Decimal(str(item['unit_price']))
        except (KeyError, InvalidOperation, ValueError) as exc:
            raise ValueError('Invalid line item') from exc
        if not quantity.is_finite() or not price.is_finite() or quantity <= 0 or price < 0:
            raise ValueError('Quantity must be positive and price nonnegative')
        total += quantity * price
    return total.quantize(CENT, rounding=ROUND_HALF_UP)


def transition(current, target, *, available=None, total=None, reason=None):
    if target not in TRANSITIONS.get(current, set()):
        raise ValueError('Invalid status transition')
    if target == 'rejected' and not (reason or '').strip():
        raise ValueError('Rejection requires a reason')
    if target == 'approved' and (available is None or total is None or total > available):
        raise ValueError('Insufficient available budget')
    return target
