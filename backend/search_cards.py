import json
import sys

from database import get_connection


def search_cards():
    if sys.stdin.isatty():
        print('Enter a card name or paste a result:', file=sys.stderr, flush=True)

    name = sys.stdin.readline().strip()

    if not name:
        print('Please enter a card name.')
        return

    # Use the same label for showing a result and looking it up again.
    query = """
        WITH cards AS (
            SELECT page_id, data,
                   concat(data->>'name', ' - ', data->>'set', ' #', data->>'card_number') AS label
            FROM parsed_cards
        )
        SELECT label, data FROM cards
    """

    exact_result = ' - ' in name and ' #' in name
    if exact_result:
        query += ' WHERE label = %s ORDER BY page_id LIMIT 1'
    else:
        query += """
            WHERE strpos(lower(data->>'name'), lower(%s)) > 0
            ORDER BY page_id
            LIMIT 5
        """

    with get_connection() as connection:
        cards = connection.execute(query, (name,)).fetchall()

    if not cards:
        print('No cards found.')
        return

    if exact_result:
        label, card = cards[0]
        print(json.dumps(card, indent=2, ensure_ascii=False))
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
            print(json.dumps(card, indent=2, ensure_ascii=False))
            return

    print('That result was not in the list.')


if __name__ == '__main__':
    search_cards()
