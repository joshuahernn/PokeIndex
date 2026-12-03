import json

from database import get_connection


def check_parsed_cards():
    with get_connection() as connection:
        count = connection.execute('SELECT COUNT(*) FROM parsed_cards').fetchone()[0]
        print('Parsed cards:', count)

        row = connection.execute(
            'SELECT data FROM parsed_cards ORDER BY page_id LIMIT 1'
        ).fetchone()

        if row is not None:
             print('Sample card:')
           #  print(json.dumps(row[0], indent=2, ensure_ascii=False))


if __name__ == '__main__':
    check_parsed_cards()
