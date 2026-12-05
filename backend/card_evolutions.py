from urllib.parse import urlsplit

from bs4 import BeautifulSoup, NavigableString


def evolution_links(html):
    if not html:
        html = ''

    soup = BeautifulSoup(html, 'lxml')
    panel = soup.select_one('.card-tabs .tab.text')

    links = {'from': {}, 'into': {}}

    if panel is None:
        return None, links

    name = panel.select_one('.name a[href]')
    section = panel.select_one('.evolves')

    name_link = None

    if name is not None:
        name_link = urlsplit(name['href']).path

    if section is not None:
        direction = None

        for part in section.descendants:
            if isinstance(part, NavigableString):
                text = part.strip().lower()

                if text == 'evolves from' or text == 'and from':
                    direction = 'from'

                elif text == 'evolves into' or text == 'and into':
                    direction = 'into'

            elif part.name == 'a':
                if part.has_attr('href') and direction is not None:
                    path = urlsplit(part['href']).path
                    text = ' '.join(part.stripped_strings)

                    links[direction][path] = text

    return name_link, links


def card_number(card):
    number = card.get('card_number')

    if not number:
        number = ''

    number = str(number)

    if number.isdecimal():
        number = str(int(number))

    return number


def get_card_evolutions(connection, card):
    result = {'from': [], 'into': []}

    query = """
        SELECT page_id, data->>'id', data->>'name', data->>'set',
               data->>'card_number', data->>'source_url'
        FROM parsed_cards
        WHERE (data->>'set' = %s OR data->>'set_code' = %s)
          AND data->>'source_url' LIKE 'https://pkmncards.com/card/%%'
        ORDER BY length(data->>'card_number'), data->>'card_number', page_id
    """

    rows = connection.execute(
        query, (card.get('set'), card.get('set_code'))
    ).fetchall()

    cards = []

    for row in rows:
        current_card = {
            'page_id': row[0],
            'id': row[1],
            'name': row[2],
            'set': row[3],
            'card_number': row[4],
            'source_url': row[5]
        }

        cards.append(current_card)

    selected = None

    for current_card in cards:
        if current_card['id'] == card['id']:
            selected = current_card
            break

    # Limitless sometimes calls the same English printing #55 instead of #055.
    if selected is None:
        if card['id'].startswith('limitless-en-') and card_number(card):
            matches = []

            for current_card in cards:
                if current_card['name'] == card.get('name'):
                    if card_number(current_card) == card_number(card):
                        matches.append(current_card)

            if len(matches) == 1:
                selected = matches[0]

    if selected is None:
        return result

    query = 'SELECT html FROM pages WHERE id = %s'

    html = connection.execute(
        query, (selected['page_id'],)
    ).fetchone()

    name_link, links = evolution_links(html[0])

    related_names = set()

    for name in links['from'].values():
        related_names.add(name)

    for name in links['into'].values():
        related_names.add(name)

    candidates = []

    for current_card in cards:
        if current_card['set'] == selected['set']:
            if current_card['name'] in related_names:
                if current_card['page_id'] != selected['page_id']:
                    candidates.append(current_card)

    if len(candidates) == 0:
        return result

    page_ids = []

    for candidate in candidates:
        page_ids.append(candidate['page_id'])

    query = 'SELECT id, html FROM pages WHERE id = ANY(%s)'

    rows = connection.execute(query, (page_ids,)).fetchall()

    pages = {}

    for row in rows:
        pages[row[0]] = row[1]

    for candidate in candidates:
        html = pages[candidate['page_id']]

        candidate_link, candidate_links = evolution_links(html)

        details = {
            'id': candidate['id'],
            'name': candidate['name'],
            'set': candidate['set'],
            'card_number': candidate['card_number'],
            'source_url': candidate['source_url']
        }

        if candidate_link in links['from']:
            result['from'].append(details)

        # A name can have several cards; confirm this printing actually evolves from it.
        if candidate_link in links['into']:
            if name_link in candidate_links['from']:
                result['into'].append(details)

    return result