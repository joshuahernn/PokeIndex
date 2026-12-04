from fastapi import APIRouter, HTTPException, Query
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb
from typing import Literal

from fastapi import APIRouter, HTTPException

from card_index import find_cards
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

    select = 'SELECT id, name, set_name AS "set", card_number, image_url, rarity FROM cards'

    with get_connection() as connection:
        with connection.cursor(row_factory=dict_row) as cursor:
            if q:
                # keep their ranking order, then page the result
                cursor.execute(f'{select} WHERE {where_sql}', params)
                rank = {card_id: i for i, card_id in enumerate(ranked_ids)}
                rows = sorted(cursor.fetchall(), key=lambda row: rank[row['id']])
                return rows[offset:offset + limit]

            # no text query: filters only, alphabetical
            cursor.execute(
                f'{select} WHERE {where_sql} '
                'ORDER BY name, set_name, card_number LIMIT %s OFFSET %s',
                params + [limit, offset],
            )
            return cursor.fetchall()

@router.get('/{card_id}')
def get_card(card_id: str):
    with get_connection() as connection:
        with connection.cursor(row_factory=dict_row) as cursor:
            cursor.execute('SELECT * FROM cards WHERE id = %s', (card_id,))
            row = cursor.fetchone()

    if row is None:
        raise HTTPException(status_code=404, detail='Card not found.')

    return row