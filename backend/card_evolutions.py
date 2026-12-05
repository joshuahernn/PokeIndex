from urllib.parse import urlsplit

from bs4 import BeautifulSoup, NavigableString


def evolution_links(html):
    soup = BeautifulSoup(html or '', 'lxml')
    panel = soup.select_one('.card-tabs .tab.text')
    name = panel.select_one('.name a[href]') if panel else None
    section = panel.select_one('.evolves') if panel else None
    links = {'from': {}, 'into': {}}
    if section:
        direction = None
        for part in section.descendants:
            if isinstance(part, NavigableString):
                text = part.strip().lower()
                if text in ('evolves from', 'and from'):
                    direction = 'from'
                elif text in ('evolves into', 'and into'):
                    direction = 'into'
            elif part.name == 'a' and part.has_attr('href') and direction:
                path = urlsplit(part['href']).path
                links[direction][path] = ' '.join(part.stripped_strings)
    return urlsplit(name['href']).path if name else None, links


def card_number(card):
    number = str(card.get('card_number') or '')
    return str(int(number)) if number.isdecimal() else number


def get_card_evolutions(connection, card):
    result = {'from': [], 'into': []}
    rows = connection.execute("""
        SELECT page_id, data->>'id', data->>'name', data->>'set',
               data->>'card_number', data->>'source_url'
        FROM parsed_cards
        WHERE (data->>'set' = %s OR data->>'set_code' = %s)
          AND data->>'source_url' LIKE 'https://pkmncards.com/card/%%'
        ORDER BY length(data->>'card_number'), data->>'card_number', page_id
    """, (card.get('set'), card.get('set_code'))).fetchall()
    fields = ('page_id', 'id', 'name', 'set', 'card_number', 'source_url')
    cards = [dict(zip(fields, row)) for row in rows]
    selected = next((c for c in cards if c['id'] == card['id']), None)

    # Limitless sometimes calls the same English printing #55 instead of #055.
    if selected is None and card['id'].startswith('limitless-en-') and card_number(card):
        matches = [c for c in cards if c['name'] == card.get('name') and card_number(c) == card_number(card)]
        if len(matches) == 1:
            selected = matches[0]
    if selected is None:
        return result

    html = connection.execute('SELECT html FROM pages WHERE id = %s', (selected['page_id'],)).fetchone()
    name_link, links = evolution_links(html[0])
    related_names = set(links['from'].values()) | set(links['into'].values())
    candidates = [c for c in cards if c['set'] == selected['set'] and c['name'] in related_names
                  and c['page_id'] != selected['page_id']]
    if not candidates:
        return result

    page_ids = [c['page_id'] for c in candidates]
    pages = dict(connection.execute('SELECT id, html FROM pages WHERE id = ANY(%s)', (page_ids,)))
    for candidate in candidates:
        candidate_link, candidate_links = evolution_links(pages[candidate['page_id']])
        details = {key: candidate[key] for key in ('id', 'name', 'set', 'card_number', 'source_url')}
        if candidate_link in links['from']:
            result['from'].append(details)
        # A name can have several cards; confirm this printing actually evolves from it.
        if candidate_link in links['into'] and name_link in candidate_links['from']:
            result['into'].append(details)
    return result
