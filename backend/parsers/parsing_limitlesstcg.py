from urllib.parse import quote, unquote, urljoin, urlsplit, urlunsplit

from card_schema import CARD_FIELDS, ENERGY


def canonical_card_url(url):
    # make sure the URL is from Limitless TCG
    parts = urlsplit(url)

    if parts.scheme not in ['http', 'https']:
        return None

    if parts.hostname not in ['limitlesstcg.com', 'www.limitlesstcg.com']:
        return None

    # only accept individual card pages
    path_parts = parts.path.rstrip('/').split('/')

    if len(path_parts) not in [4, 5]:
        return None

    if path_parts[0] != '' or path_parts[1] != 'cards':
        return None

    # URLs without a language use the same English card ID
    if len(path_parts) == 4:
        path_parts.insert(2, 'en')

    language = path_parts[2]

    if len(language) != 2 or not language.isascii() or not language.islower() or not language.isalpha():
        return None

    for i in range(3, len(path_parts)):
        part = path_parts[i]

        # Unown also has cards numbered ! and ?
        if i == 4:
            part = unquote(part)
            if part in ['!', '?']:
                continue

        if not part:
            return None

        for character in part:
            if not character.isascii():
                return None

            if not character.isalnum() and character != '-':
                return None

    # remove anything extra from the URL to avoid duplicates
    path_parts[4] = quote(unquote(path_parts[4]), safe='')
    path = '/'.join(path_parts)

    return urlunsplit(('https', 'limitlesstcg.com', path, '', ''))


def parse_card(soup, url):
    # get the card information from the HTML page
    url = canonical_card_url(url)

    if url is None:
        return None

    panel = soup.select_one('.card-page-main')

    if panel is None:
        raise ValueError('Card panel missing; check the page or its HTML layout')

    def clean(text):
        return ' '.join(text.split())

    # helper to get the text from an HTML element
    def value(selector):
        element = panel.select_one(selector)

        if element is not None:
            return clean(element.get_text(' ', strip=True))

        return None

    # helper to read a number from the beginning of some text
    def leading_number(text):
        number = ''

        for character in text:
            if character.isdigit():
                number += character
            else:
                break

        return number

    # create an empty card to store all the information
    card = {}

    for field in CARD_FIELDS:
        card[field] = None

    path_parts = urlsplit(url).path.strip('/').split('/')
    path_parts[-1] = unquote(path_parts[-1])

    card['id'] = 'limitless-' + '-'.join(path_parts[1:])
    card['source_url'] = url
    card['types'] = []
    card['attacks'] = []
    card['warnings'] = []

    # get the basic card information
    card['name'] = value('.card-text-name')
    card['artist'] = value('.card-text-artist a')

    # get the Pokemon HP from the title
    title = value('.card-text-title') or ''
    words = title.split()

    for i in range(1, len(words)):
        if words[i] == 'HP':
            if words[i - 1].isdigit():
                card['hp'] = int(words[i - 1])
                break

    # get the Pokemon types
    title_parts = title.split(' - ')

    for i in range(2, len(title_parts)):
        hp_words = title_parts[i].split()

        if len(hp_words) >= 2:
            if hp_words[0].isdigit() and hp_words[1] == 'HP':
                type_text = ' - '.join(title_parts[1:i])
                types = type_text.split('/')

                for pokemon_type in types:
                    card['types'].append(clean(pokemon_type))

                break

    # get the Pokemon stage
    card_type = value('.card-text-type') or ''
    type_parts = card_type.split(' - ')

    if len(type_parts) > 1:
        if type_parts[0] == 'Pokémon':
            card['stage'] = clean(type_parts[1])

    # get the card set and set code
    set_text = value('.prints-current-details .text-lg') or ''

    if '(' in set_text and set_text.endswith(')'):
        set_name, set_code = set_text.rsplit('(', 1)
        set_code = set_code[:-1].strip()

        if set_name.strip() and set_code and ')' not in set_code:
            card['set'] = clean(set_name)
            card['set_code'] = set_code

    if card['set_code'] is None:
        if set_text:
            card['set'] = set_text

        card['set_code'] = path_parts[2]

    # get the card number and total cards in the set
    printing = value('.prints-current-details > span:not(.text-lg)') or ''

    if '#' in printing:
        number_text = printing.split('#', 1)[1].strip()
        number = ''

        if number_text.startswith(('!', '?')):
            number = number_text[0]

        else:
            for character in number_text:
                if character.isascii() and (character.isalnum() or character == '-'):
                    number += character
                else:
                    break

        if number:
            card['card_number'] = number
            remaining = number_text[len(number):].strip()

            if remaining.startswith('/'):
                total = leading_number(remaining[1:].strip())

                if total:
                    card['set_total'] = int(total)

    if card['card_number'] is None:
        card['card_number'] = path_parts[3]

    # get the card rarity
    if '·' in printing:
        rarity = clean(printing.split('·', 1)[1])

        if rarity:
            card['rarity'] = rarity

    # get weakness, resistance, and retreat cost
    wrr = value('.card-text-wrr') or ''

    if 'Weakness:' in wrr and 'Resistance:' in wrr:
        weakness = wrr.split('Weakness:', 1)[1].split('Resistance:', 1)[0]
        card['weakness'] = clean(weakness)

    if 'Resistance:' in wrr and 'Retreat:' in wrr:
        resistance = wrr.split('Resistance:', 1)[1].split('Retreat:', 1)[0]
        card['resistance'] = clean(resistance)

    if 'Retreat:' in wrr:
        retreat = wrr.split('Retreat:', 1)[1].strip()
        retreat_number = leading_number(retreat)

        if retreat_number:
            card['retreat_cost'] = int(retreat_number)

    # change none to n/a for weakness and resistance
    for field in ['weakness', 'resistance']:
        if card[field]:
            if card[field].lower() == 'none':
                card[field] = 'n/a'

    # get the card image
    image = panel.select_one('.card-image img')

    if image is not None:
        image_url = image.get('data-src') or image.get('src')

        if image_url:
            card['image_url'] = urljoin(url, image_url)

    # get the card text
    card['card_text'] = value('.card-text')

    # go through the attacks on the card
    attacks = panel.select('.card-text-attack')

    for attack in attacks:
        info = attack.select_one('.card-text-attack-info')

        if info is None:
            raw = clean(attack.get_text(' ', strip=True))

            card['warnings'].append('Unrecognized attack structure: ' + raw)
            continue

        # get the energy needed for the attack
        energy_cost = []
        symbols = info.select('.ptcg-symbol')

        for symbol in symbols:
            energy_text = symbol.get_text(strip=True)

            for energy in energy_text:
                if energy.isspace() or energy == '0':
                    continue

                if energy in ENERGY:
                    energy_cost.append(ENERGY[energy])
                else:
                    energy_cost.append(energy)

        # get the attack name without including the energy
        heading_parts = []

        for node in info.children:
            if getattr(node, 'name', None) is not None:
                if 'ptcg-symbol' in node.get('class', []):
                    continue

                heading_parts.append(node.get_text(' ', strip=True))
            else:
                heading_parts.append(str(node))

        heading = clean(' '.join(heading_parts))

        # get the attack name and damage
        name = heading
        damage = None
        attack_parts = heading.rsplit(' ', 1)

        if len(attack_parts) == 2:
            possible_damage = attack_parts[1]
            damage_number = possible_damage

            if damage_number and damage_number[-1] in '+×x−-':
                damage_number = damage_number[:-1]

            if damage_number.isdigit():
                name = clean(attack_parts[0])
                damage = possible_damage

        # skip attacks without a name
        if not name:
            raw = clean(info.get_text(' ', strip=True))

            card['warnings'].append('Attack name missing: ' + raw)
            continue

        # get the attack description
        description = ''
        effect = attack.select_one('.card-text-attack-effect')

        if effect is not None:
            description = clean(effect.get_text(' ', strip=True))

        # save the attack information
        attack_info = {
            'name': name,
            'energy_cost': energy_cost,
            'damage': damage,
            'text': description
        }

        card['attacks'].append(attack_info)

    # check if any important card information is missing
    required_fields = ['name', 'set', 'card_number']

    for field in required_fields:
        if not card[field]:
            card['warnings'].append('Missing required field: ' + field)

    return card
