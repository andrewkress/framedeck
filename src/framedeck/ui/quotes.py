"""Shared market cards. Providers supply localized times and quote status."""

from dataclasses import dataclass
from datetime import datetime

from . import CYAN, GREEN, MUTED, PANEL, PANEL2, RED, WHITE, YELLOW, fit_text, font, rounded


@dataclass(frozen=True)
class QuoteCard:
    ticker: str
    name: str
    currency: str
    price: str | None = None
    change: float | None = None
    timestamp: datetime | None = None
    status: str = ""
    warning: bool = False


def card_boxes(count):
    """Fill the space between the common header and deck controls in reading order."""
    if not 1 <= count <= 4:
        raise ValueError("Expected one to four quotes")
    rows = {1: (1,), 2: (2,), 3: (1, 2), 4: (2, 2)}[count]
    for i, columns in enumerate(rows):
        top = 52 + 124 * i
        bottom = 291 if len(rows) == 1 else top + 115
        if columns == 1:
            yield (18, top, 462, bottom)
        else:
            yield (18, top, 236, bottom)
            yield (244, top, 462, bottom)


def draw_quotes(draw, cards, today, period):
    for box, card in zip(card_boxes(len(cards)), cards, strict=True):
        left, top, right, bottom = box
        tall = bottom - top > 150
        wide = right - left > 300
        rounded(draw, box, 12, PANEL, outline=(39, 56, 79))
        pad = 20 if wide else 13
        x, end = left + pad, right - pad
        width = end - x
        y = top + (30 if tall else 21)
        symbol = font(24 if tall else 17, True)
        ticker = fit_text(draw, card.ticker, symbol, width * .58)
        draw.text((x, y), ticker, font=symbol, fill=CYAN, anchor="lm")
        label = font(14 if tall else 12)
        room = width - draw.textlength(ticker, font=symbol) - 8
        draw.text((end, y), fit_text(draw, card.name, label, room),
                  font=label, fill=MUTED, anchor="rm")

        mid = (top + bottom) // 2 - (12 if tall else 2)
        if card.price is None:
            draw.text((x, mid), "Price unavailable", font=font(15), fill=MUTED, anchor="lm")
            continue
        unit = font(14 if tall else 11, True)
        room = width - draw.textlength(card.currency, font=unit) - 8
        size = (52 if wide else 32) if tall else (34 if wide else 25)
        while size > 12 and draw.textlength(card.price, font=font(size, True)) > room:
            size -= 1
        draw.text((x, mid), card.price, font=font(size, True), fill=WHITE, anchor="lm")
        draw.text((end, mid), card.currency, font=unit, fill=MUTED, anchor="rm")

        pct = card.change
        delta = "–" if pct is None else "0.00%" if pct == 0 else f"{pct:+.2f}%"
        if len(delta) > 9:
            delta = f"{pct:+.2g}%"
        color = MUTED if not pct else GREEN if pct > 0 else RED
        tint = PANEL2 if not pct else (19, 57, 52) if pct > 0 else (63, 32, 44)
        y = bottom - (65 if tall else 21)
        text = f"{period}  {delta}"
        badge_size = 16 if tall else 12
        limit = width - (16 if tall else 100)
        while badge_size > 9 and draw.textlength(text, font=font(badge_size, True)) > limit:
            badge_size -= 1
        badge = font(badge_size, True)
        box_end = x + int(draw.textlength(text, font=badge)) + 16
        h = 16 if tall else 12
        rounded(draw, (x, y - h, box_end, y + h), 7, tint)
        draw.text((x + 8, y), text, font=badge, fill=color, anchor="lm")
        stamp = card.timestamp
        if stamp:
            time = stamp.strftime("%-I:%M %p" if stamp.date() == today else "%b %-d, %Y")
            draw.text((end, bottom - 26 if tall else y), time,
                      font=font(13 if tall else 11), fill=MUTED, anchor="rm")
        if card.status:
            draw.text((x, bottom - 26) if tall else (end, y - 14), card.status,
                      font=font(12 if tall else 10, True), fill=YELLOW if card.warning else MUTED,
                      anchor="lm" if tall else "rm")
