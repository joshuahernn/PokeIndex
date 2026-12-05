import csv
from pathlib import Path


PRICE_SAMPLE = Path(__file__).with_name('Sample') / 'pricecharting_sample.csv'
GRADES = ('ungraded', 'grade_7', 'grade_8', 'grade_9', 'grade_9_5', 'psa_10')


def printing_key(card):
    name = (card.get('name') or '').strip().casefold()
    set_code = (card.get('set_code') or '').strip().casefold()
    number = str(card.get('card_number') or '').strip().casefold()
    if number.isdecimal():
        number = str(int(number))  # Both 055 and 55 refer to the same card number.
    return name, set_code, number


def load_price_sample():
    by_id = {}
    by_printing = {}
    if not PRICE_SAMPLE.is_file():
        return by_id, by_printing

    with PRICE_SAMPLE.open(encoding='utf-8', newline='') as file:
        for row in csv.DictReader(file):
            by_id.setdefault(row['id'], row)
            key = printing_key(row)
            if all(key):
                by_printing.setdefault(key, []).append(row)
    return by_id, by_printing


def find_card_prices(card, by_id, by_printing):
    card_id = card['id']
    row = by_id.get(card_id)
    if row is None:
        # The other parser can give the same English printing a different ID.
        matches = by_printing.get(printing_key(card), [])
        if len(matches) != 1:
            return None
        row = matches[0]
        if card_id.startswith('limitless-') and not card_id.startswith('limitless-en-'):
            return None
        # Edition stamps and alternate printings were verified for the exact sample ID.
        if row['match_note'] or card_id.startswith('limitless-') == row['id'].startswith('limitless-'):
            return None
    if row['price_source'] not in ('saved_product_page', 'saved_set_page'):
        return None

    prices = {}
    for grade in GRADES:
        value = row[grade + '_usd']
        prices[grade] = float(value) if value else None

    return {
        'url': row['pricecharting_url'],
        'source_url': row['price_source_url'],
        'captured_at_utc': row['captured_at_utc'],
        'prices_usd': prices,
    }


def get_card_prices(card):
    by_id, by_printing = load_price_sample()
    return find_card_prices(card, by_id, by_printing)


def get_priced_card_ids(cards, price_sample=None):
    priced_ids = set()
    if not cards:
        return priced_ids

    if price_sample is None:
        price_sample = load_price_sample()
    by_id, by_printing = price_sample
    for card in cards:
        prices = find_card_prices(card, by_id, by_printing)
        if prices and any(value is not None for value in prices['prices_usd'].values()):
            priced_ids.add(card['id'])
    return priced_ids
