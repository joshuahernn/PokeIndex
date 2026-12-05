from typing import Literal

from fastapi import APIRouter, HTTPException

from card_index import find_cards, get_card_details
from database import get_connection


router = APIRouter(prefix='/api/cards', tags=['Cards'])


@router.get('')
def get_cards(q: str = '', mode: Literal['AND', 'OR'] = 'AND'):
    with get_connection() as connection:
        cards = find_cards(connection, q.strip(), mode)

    fields = ('id', 'name', 'set', 'card_number', 'image_url')
    return [{field: card.get(field) for field in fields} for card in cards]


@router.get('/{card_id}')
def get_card(card_id: str):
    query = "SELECT data FROM parsed_cards WHERE data->>'id' = %s"

    with get_connection() as connection:
        row = connection.execute(query, (card_id,)).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail='Card not found.')
        return get_card_details(connection, row[0])
