from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException, Query

from card_decklists import get_deck_counts
from card_details import get_card_details
from card_index import select_card_rows
from card_prices import get_priced_card_ids, load_price_sample
from database import get_connection


router = APIRouter(prefix='/api/cards', tags=['Cards'])


def matching_cards(connection, cursor, has_price, has_decks):
    price_sample = load_price_sample()
    fields = ('id', 'name', 'set', 'card_number', 'image_url', 'rarity')
    # Read candidates in ranked order until we have enough matches for this page.
    while rows := cursor.fetchmany(256):
        cards = [row[0] for row in rows]
        priced_ids = get_priced_card_ids(cards, price_sample)
        if has_price:
            cards = [card for card in cards if card['id'] in priced_ids]

        deck_counts = get_deck_counts(connection, cards)
        for card in cards:
            deck_count = deck_counts[card['id']]
            if has_decks and deck_count == 0:
                continue
            result = {field: card.get(field) for field in fields}
            result['has_price'] = card['id'] in priced_ids
            result['deck_count'] = deck_count
            yield result


@router.get('')
def get_cards(
    q: str = '', mode: Literal['AND', 'OR'] = 'AND',
    limit: Annotated[int, Query(ge=1, le=100)] = 5,
    offset: Annotated[int, Query(ge=0)] = 0,
    has_price: bool = False, has_decks: bool = False,
):
    with get_connection() as connection, connection.cursor(name='catalog_search') as cursor:
        if has_price or has_decks:
            # Apply the offset to matching cards, so rarer matches can still fill a page.
            select_card_rows(cursor, q.strip(), mode)
        else:
            select_card_rows(cursor, q.strip(), mode, limit, offset)
            offset = 0

        results = []
        for card in matching_cards(connection, cursor, has_price, has_decks):
            if offset:
                offset -= 1
                continue
            results.append(card)
            if len(results) == limit:
                break
    return results


@router.get('/{card_id}')
def get_card(card_id: str):
    query = "SELECT data FROM parsed_cards WHERE data->>'id' = %s"

    with get_connection() as connection:
        row = connection.execute(query, (card_id,)).fetchone()

        if row is None:
            raise HTTPException(status_code=404, detail='Card not found.')
        return get_card_details(connection, row[0])
