from card_decklists import get_card_decklists
from card_evolutions import get_card_evolutions
from card_prices import get_card_prices


def get_card_details(connection, card):
    # Only load the extra information when someone opens a card.
    details = card.copy()
    if not details.get('supertype') and (card.get('hp') is not None or card.get('stage')):
        details['supertype'] = 'Pokémon'
    details['evolution_line'] = get_card_evolutions(connection, card)
    details['decklists'] = get_card_decklists(connection, card)
    details['pricecharting'] = get_card_prices(card)
    return details
