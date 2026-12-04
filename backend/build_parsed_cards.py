from psycopg.types.json import Jsonb

from database import get_connection


def main():
    with get_connection() as connection:
        connection.execute('DROP TABLE IF EXISTS parsed_cards')
        connection.execute("""
            CREATE TABLE parsed_cards (
                page_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
                data JSONB NOT NULL
            )
        """)

        rows = connection.execute("""
            SELECT id, source_url, name, set_name, set_code, card_number,
                   set_total, series, hp, types, supertype, stage, subtype,
                   rarity, artist, weakness, resistance, retreat_cost,
                   image_url, attacks, card_text, warnings
            FROM cards ORDER BY id
        """).fetchall()

        records = []
        for r in rows:
            data = {
                'id': r[0], 'source_url': r[1], 'name': r[2], 'set': r[3],
                'set_code': r[4], 'card_number': r[5], 'set_total': r[6],
                'series': r[7], 'hp': r[8], 'types': r[9], 'supertype': r[10],
                'stage': r[11], 'subtype': r[12], 'rarity': r[13],
                'artist': r[14], 'weakness': r[15],
                'resistance': r[16] or 'n/a', 'retreat_cost': r[17],
                'image_url': r[18], 'attacks': r[19], 'card_text': r[20],
                'warnings': r[21],
            }
            records.append((Jsonb(data),))

        with connection.cursor() as cursor:
            cursor.executemany('INSERT INTO parsed_cards (data) VALUES (%s)', records)

    print('Built parsed_cards with', len(records), 'cards')


if __name__ == '__main__':
    main()