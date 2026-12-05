from collections import Counter
from functools import lru_cache
from unicodedata import combining, normalize
from urllib.parse import unquote, urljoin, urlsplit

from lxml import html

from card_schema import ENERGY
from database import get_connection
from parsers.parsing_limitlesstcg import canonical_card_url


def number_key(number):
    if not number:
        number = ''

    number = str(number)
    number = number.strip()
    number = number.upper()

    if number.isdecimal():
        number = str(int(number))

    return number


def name_key(name):
    name = name.casefold()
    name = normalize('NFKD', name)
    name = name.replace('’', "'")

    result = ''

    for ch in name:
        if not combining(ch):
            if ch != ' ' and ch != '-':
                result += ch

    return result


def pkmncards_name(name):
    # PkmnCards includes these labels and energy symbols in its card titles.
    name = name_key(name)
    name = name.removesuffix('prismstar')
    name = name.removesuffix('teamflaregear')

    if name.startswith('unitenergy'):
        name = name.replace('{', '')
        name = name.replace('}', '')
        return name

    if name.startswith('basic{') and name.endswith('}energy'):
        name = name.removeprefix('basic')

    for symbol, energy in ENERGY.items():
        symbol = '{' + symbol.lower() + '}'
        energy = energy.lower()

        name = name.replace(symbol, energy)

    return name


@lru_cache(maxsize=4096)
def limitless_printing(url):
    canonical = canonical_card_url(url)

    if not canonical:
        return None

    path = urlsplit(canonical).path
    path = path.strip('/')

    parts = path.split('/')

    language = parts[1]
    code = parts[2].upper()
    number = unquote(parts[3])
    number = number_key(number)

    return language, code, number


def deck_cards(body):
    # Read the printed card links in the decklist, along with their actual quantities.
    document = html.fromstring(body)

    cards = Counter()

    rows = document.xpath('//div[@class="decklist-card"]/a[@class="card-link"]')

    for row in rows:
        url = row.get('href', '')
        url = urljoin('https://limitlesstcg.com', url)

        key = limitless_printing(url)

        name = row.findtext('span[@class="card-name"]', '')
        name = name.strip()

        copies = row.findtext('span[@class="card-count"]', '')
        copies = copies.strip()

        if key and name and copies.isdecimal():
            language = key[0]
            code = key[1]
            number = key[2]

            name = name_key(name)
            copies = int(copies)

            printing = (language, code, number, name)

            cards[printing] += copies

    return cards


def build_decklists(connection):
    # Replace the index in one transaction so searches can use the last completed build.
    with connection.transaction():
        connection.execute("SELECT pg_advisory_xact_lock(hashtext('pokeindex:decklist_cards'))")

        query = """
            CREATE TABLE IF NOT EXISTS decklist_cards (
                language TEXT NOT NULL,
                set_code TEXT NOT NULL,
                card_number TEXT NOT NULL,
                card_name TEXT NOT NULL,
                deck_page_id BIGINT REFERENCES pages(id),
                copies INTEGER NOT NULL,
                PRIMARY KEY (language, set_code, card_number, card_name, deck_page_id)
            )
        """

        connection.execute(query)
        connection.execute('DELETE FROM decklist_cards')

        decks = 0
        entries = 0

        with connection.cursor(name='saved_decklists') as source:
            with connection.cursor() as writer:
                query = """
                    SELECT id, html FROM pages
                    WHERE url ~ '^https://limitlesstcg[.]com/decks/list/[0-9]+$'
                      AND html IS NOT NULL AND html <> ''
                    ORDER BY id
                """

                source.execute(query)

                while True:
                    pages = source.fetchmany(40)

                    if not pages:
                        break

                    query = """
                        COPY decklist_cards (
                            language, set_code, card_number,
                            card_name, deck_page_id, copies
                        ) FROM STDIN
                    """

                    with writer.copy(query) as output:
                        for page in pages:
                            page_id = page[0]
                            body = page[1]

                            cards = deck_cards(body)

                            if cards:
                                decks += 1

                            for printing, copies in cards.items():
                                language = printing[0]
                                code = printing[1]
                                number = printing[2]
                                name = printing[3]

                                row = (language, code, number, name, page_id, copies)

                                output.write_row(row)

                            entries += len(cards)

    return decks, entries


def deck_printing_key(card):
    url = card.get('source_url')

    if not url:
        url = ''

    host = urlsplit(url).hostname

    if host == 'limitlesstcg.com' or host == 'www.limitlesstcg.com':
        printing = limitless_printing(url)

        if not printing:
            return None

        language = printing[0]
        code = printing[1]
        number = printing[2]

        name = None  # The deck links identify this Limitless printing directly.

    elif host == 'pkmncards.com' or host == 'www.pkmncards.com':
        language = 'en'

        code = card.get('set_code')

        if not code:
            code = ''

        code = code.upper()

        number = number_key(card.get('card_number'))

        name = card.get('name')

        if not name:
            name = ''

        name = pkmncards_name(name)

        if card.get('set') == 'Sword & Shield Promos':
            code = 'SP'

        # Limitless omits the series prefix on the numbers for these promo sets.
        prefix = None

        if code == 'BWP':
            prefix = 'BW'

        elif code == 'SMP':
            prefix = 'SM'

        elif code == 'XYP':
            prefix = 'XY'

        elif code == 'SP':
            prefix = 'SWSH'

        if prefix:
            number = number.removeprefix(prefix)
            number = number_key(number)

        if not code or not number or not name:
            return None

    else:
        return None

    return language, code, number, name


def has_deck_index(connection):
    row = connection.execute("SELECT to_regclass('decklist_cards')").fetchone()
    return row[0] is not None


def get_deck_counts(connection, cards):
    counts = {}
    printings = []
    for card in cards:
        card_id = card['id']
        counts[card_id] = 0
        key = deck_printing_key(card)
        if key:
            printings.append((card_id, *key))

    if not printings or not has_deck_index(connection):
        return counts

    # Look up the whole result page in one query. A deck can use several copies.
    placeholders = ', '.join(['(%s, %s, %s, %s, %s)'] * len(printings))
    query = f"""
        SELECT c.id, count(DISTINCT d.deck_page_id)
        FROM (VALUES {placeholders}) AS c(id, language, set_code, card_number, card_name)
        JOIN decklist_cards d ON d.language = c.language AND d.set_code = c.set_code
            AND d.card_number = c.card_number
            AND (c.card_name IS NULL OR d.card_name = c.card_name)
        GROUP BY c.id
    """
    values = [value for printing in printings for value in printing]
    for card_id, count in connection.execute(query, values):
        counts[card_id] = count
    return counts


def get_card_decklists(connection, card):
    key = deck_printing_key(card)
    if not key or not has_deck_index(connection):
        return []

    language, code, number, name = key
    query = """
        SELECT p.title, p.url, d.copies
        FROM decklist_cards d JOIN pages p ON p.id = d.deck_page_id
        WHERE d.language = %s AND d.set_code = %s AND d.card_number = %s
          AND (%s::text IS NULL OR d.card_name = %s)
        ORDER BY p.id
    """

    rows = connection.execute(
        query, (language, code, number, name, name)
    ).fetchall()

    decks = []

    for row in rows:
        title = row[0]
        url = row[1]
        copies = row[2]

        if not title:
            title = ''

        label = title.removesuffix(' – Limitless')

        deck, separator, player = label.rpartition(' by ')

        if not separator:
            deck = label
            player = None

        details = {
            'name': deck,
            'player': player,
            'url': url,
            'copies': copies
        }

        decks.append(details)

    return decks


if __name__ == '__main__':
    with get_connection() as connection:
        decks, entries = build_decklists(connection)

    print('Indexed', entries, 'card entries from', decks, 'saved Limitless decklists.')
