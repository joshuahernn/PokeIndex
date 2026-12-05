import json
import sys

from card_index import find_cards, get_card_details
from database import get_connection


def print_card(connection, card):
    details = get_card_details(connection, card)
    print(json.dumps(details, indent=2, ensure_ascii=False))


def search_cards():
    if sys.stdin.isatty():
        print('Enter search terms or paste a result:', file=sys.stderr, flush=True)

    name = sys.stdin.readline().strip()

    if not name:
        print('Please enter a card name.')
        return

    exact_result = ' - ' in name and ' #' in name
    with get_connection() as connection:
        if exact_result:
            row = connection.execute("""
                SELECT data FROM parsed_cards
                WHERE concat(data->>'name', ' - ', data->>'set', ' #', data->>'card_number') = %s
                ORDER BY page_id LIMIT 1
            """, (name,)).fetchone()
            if row is None:
                print('No cards found.')
            else:
                print_card(connection, row[0])
            return

        results = find_cards(connection, name)

    cards = []
    for card in results:
        label = f"{card.get('name') or ''} - {card.get('set') or ''} #{card.get('card_number') or ''}"
        cards.append((label, card))

    if not cards:
        print('No cards found.')
        return

    for label, card in cards:
        print(label)

    if sys.stdin.isatty():
        print('Paste a result to see its details, or press Return to finish:', file=sys.stderr, flush=True)

    selected = sys.stdin.readline().strip()
    if not selected:
        return

    for label, card in cards:
        if selected == label:
            with get_connection() as connection:
                print_card(connection, card)
            return

    print('That result was not in the list.')


if __name__ == '__main__':
    search_cards()
