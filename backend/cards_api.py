from itertools import islice
from typing import Literal

from fastapi import APIRouter, HTTPException, Query
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from card_decklists import get_deck_counts
from card_details import get_card_details
from card_index import find_cards
from card_prices import get_priced_card_ids, load_price_sample
from database import get_connection


router = APIRouter(prefix='/api/cards', tags=['Cards'])


# Lists the clickable values for each filter, with how many cards have each.
# This route must stay above /{card_id}, or "filters" would be read as a card id.
@router.get('/filters')
def get_filters():
    def column_sql(column):
        return f"""
            SELECT {column} AS value, COUNT(*) AS count FROM cards
            WHERE {column} IS NOT NULL AND {column} <> ''
            GROUP BY {column} ORDER BY count DESC, value
        """

    queries = {
        'supertype': column_sql('supertype'),
        'type': """
            SELECT t AS value, COUNT(*) AS count
            FROM cards, jsonb_array_elements_text(types) AS t
            GROUP BY t ORDER BY count DESC, value
        """,
        'stage': column_sql('stage'),
        'subtype': column_sql('subtype'),
        'rarity': column_sql('rarity'),
        'weakness': column_sql('weakness'),
        'set': """
            SELECT set_name AS value, COUNT(*) AS count FROM cards
            WHERE set_name IS NOT NULL
            GROUP BY set_name ORDER BY set_name
        """,
    }

    result = {}
    with get_connection() as connection:
        with connection.cursor(row_factory=dict_row) as cursor:
            for key, sql in queries.items():
                cursor.execute(sql)
                result[key] = cursor.fetchall()
    return result


def cards_with_badges(connection, rows, has_price, has_decks):
    # Look up the printing information needed for the price and deck badges in batches.
    rows = iter(rows)
    price_sample = load_price_sample()
    while batch := list(islice(rows, 256)):
        ids = [card['id'] for card in batch]
        with connection.cursor(row_factory=dict_row) as cursor:
            cursor.execute("""
                SELECT id, name, set_name AS "set", card_number, set_code, source_url
                FROM cards WHERE id = ANY(%s)
            """, (ids,))
            printings = cursor.fetchall()

        priced = get_priced_card_ids(printings, price_sample)
        if has_price:
            printings = [card for card in printings if card['id'] in priced]
        counts = get_deck_counts(connection, printings)
        for card in batch:
            if card['id'] not in counts:
                continue
            card['has_price'] = card['id'] in priced
            card['deck_count'] = counts[card['id']]
            if not has_decks or card['deck_count']:
                yield card


@router.get('')
def get_cards(
    q: str = '',
    mode: Literal['AND', 'OR'] = 'AND',
    supertype: str = '',
    card_type: str = Query('', alias='type'),
    stage: str = '',
    subtype: str = '',
    rarity: str = '',
    weakness: str = '',
    set_name: str = Query('', alias='set'),
    limit: int = 40,
    offset: int = 0,
    has_price: bool = False,
    has_decks: bool = False,
):
    where = []
    params = []
    q = q.strip()
    ranked_ids = []

    # Their ranked search decides which cards match and in what order
    if q:
        with get_connection() as connection:
            ranked_ids = [card['id'] for card in find_cards(connection, q, mode, limit=1000)]
        if not ranked_ids:
            return []

        where.append('id = ANY(%s)')
        params.append(ranked_ids)

    # Column names are fixed here, never taken from the request
    for column, value in [
        ('supertype', supertype),
        ('stage', stage),
        ('subtype', subtype),
        ('rarity', rarity),
        ('weakness', weakness),
        ('set_name', set_name),
    ]:
        if value:
            where.append(f'{column} = %s')
            params.append(value)

    if card_type:
        where.append('types @> %s')
        params.append(Jsonb([card_type]))

    limit = max(1, min(limit, 100))
    offset = max(0, offset)
    where_sql = ' AND '.join(where) or 'TRUE'

    filter_badges = has_price or has_decks
    select = 'SELECT id, name, set_name AS "set", card_number, image_url, rarity FROM cards'

    with get_connection() as connection:
        with connection.cursor(row_factory=dict_row) as cursor:
            if q:
                # keep their ranking order, then page the result
                cursor.execute(f'{select} WHERE {where_sql}', params)
                rank = {card_id: i for i, card_id in enumerate(ranked_ids)}
                rows = sorted(cursor.fetchall(), key=lambda row: rank[row['id']])
                if not filter_badges:
                    rows = rows[offset:offset + limit]
            else:
                # no text query: filters only, alphabetical
                cursor.execute(
                    f'{select} WHERE {where_sql} '
                    'ORDER BY name, set_name, card_number LIMIT %s OFFSET %s',
                    params + ([None, 0] if filter_badges else [limit, offset]),
                )
                rows = cursor

            # Price and deck availability must be checked before paging those results.
            matches = cards_with_badges(connection, rows, has_price, has_decks)
            start = offset if filter_badges else 0
            return list(islice(matches, start, start + limit))


@router.get('/{card_id}')
def get_card(card_id: str):
    with get_connection() as connection:
        with connection.cursor(row_factory=dict_row) as cursor:
            cursor.execute('SELECT * FROM cards WHERE id = %s', (card_id,))
            row = cursor.fetchone()

        if row is None:
            raise HTTPException(status_code=404, detail='Card not found.')

        row['set'] = row['set_name']
        return get_card_details(connection, row)
