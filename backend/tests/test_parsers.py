import csv
import json
import sys
from pathlib import Path

from bs4 import BeautifulSoup

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from parsers import parsing_limitlesstcg
from parsers import parsing_pkmncards
from card_schema import CARD_FIELDS


def parse_output():

    # allow large HTML pages in the CSV
    csv.field_size_limit(sys.maxsize)

    backend = Path(__file__).resolve().parents[1]

    input_file = backend / 'Sample' / 'output.csv'
    output_file = backend / 'Sample' / 'parsedoutput.csv'
    cards = []

    # read the HTML pages from the CSV
    with open(input_file, encoding='utf-8-sig', newline='') as file:

        reader = csv.DictReader(file)

        for row in reader:
            url = row['URL']

            # choose the parser for this website
            if parsing_pkmncards.canonical_card_url(url):
                parser = parsing_pkmncards

            elif parsing_limitlesstcg.canonical_card_url(url):
                parser = parsing_limitlesstcg

            else:
                continue

            soup = BeautifulSoup(row['HTML'], 'html.parser')

            card = parser.parse_card(soup, url)

            if card is not None:
                cards.append(card)

    # save the parsed cards to a new CSV
    with open(output_file, 'w', encoding='utf-8', newline='') as file:

        writer = csv.DictWriter(file, fieldnames=CARD_FIELDS)
        writer.writeheader()

        for card in cards:

            # store lists as JSON inside their CSV cells
            for field in ['types', 'attacks', 'warnings']:
                card[field] = json.dumps(card[field], ensure_ascii=False)

            writer.writerow(card)

    print("Parsed", len(cards), "cards.")
    print("Saved to:", output_file)


if __name__ == '__main__':
    parse_output()
