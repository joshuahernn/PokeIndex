from fastapi import APIRouter, HTTPException
from psycopg.rows import dict_row

from database import get_connection


router = APIRouter(prefix='/api/cards', tags=['Cards'])


@router.get('')
def get_cards(q: str = ''):
    query = """
        SELECT data->>'id' AS id,
               data->>'name' AS name,
               data->>'set' AS "set",
               data->>'card_number' AS card_number,
               data->>'image_url' AS image_url
        FROM parsed_cards
        WHERE strpos(lower(coalesce(data->>'name', '')), lower(%s)) > 0
        ORDER BY page_id
        LIMIT 5
    """

    with get_connection() as connection:
        with connection.cursor(row_factory=dict_row) as cursor:
            cursor.execute(query, (q.strip(),))
            return cursor.fetchall()


@router.get('/{card_id}')
def get_card(card_id: str):
    query = "SELECT data FROM parsed_cards WHERE data->>'id' = %s"

    with get_connection() as connection:
        row = connection.execute(query, (card_id,)).fetchone()

    if row is None:
        raise HTTPException(status_code=404, detail='Card not found.')

    return row[0]
