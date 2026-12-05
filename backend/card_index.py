from pathlib import Path

from whoosh import index
from whoosh.analysis import LowercaseFilter, RegexTokenizer
from whoosh.fields import Schema, STORED, TEXT
from whoosh.qparser import AndGroup, OrGroup, QueryParser
from whoosh.writing import CLEAR

from bm25 import BM_25
from card_decklists import get_card_decklists
from card_evolutions import get_card_evolutions
from database import get_connection
from page_rank import build_page_ranks


INDEX_DIR = Path(__file__).with_name('whoosh_index')
analyzer = RegexTokenizer(r'\w+') | LowercaseFilter()


def load_documents(connection):
    # load the parsed cards from the database
    with connection.cursor(name='card_documents') as cursor:
        cursor.execute('SELECT page_id, data FROM parsed_cards ORDER BY page_id')
        yield from cursor


def card_words(card):
    fields = [card.get(field) for field in ('name', 'set', 'set_code', 'card_number')]
    text = card.get('card_text') or ''
    fields.append(text)
    for attack in card.get('attacks') or []:
        for field in ('name', 'text'):
            value = attack.get(field)
            if value and value not in text:
                fields.append(value)

    content = ' '.join(str(value) for value in fields if value)
    return [token.text for token in analyzer(content)]


def build_index():
    with get_connection() as connection:
        connection.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY')
        # Only one build can replace this index at a time.
        if not connection.execute(
            "SELECT pg_try_advisory_xact_lock(hashtext('pokeindex:card_index'))"
        ).fetchone()[0]:
            raise RuntimeError('A card index build is already running.')

        print('Calculating PageRank...', flush=True)
        ranks = build_page_ranks(connection)
        print('Pages ranked:', len(ranks), flush=True)

        INDEX_DIR.mkdir(exist_ok=True)
        if index.exists_in(INDEX_DIR):
            search_db = index.open_dir(INDEX_DIR)
        else:
            schema = Schema(page_id=STORED, page_rank=STORED, length=STORED,
                            Text=TEXT(analyzer=analyzer, phrase=False))
            search_db = index.create_in(INDEX_DIR, schema)

        print('Building index...', flush=True)
        with search_db.writer() as writer:
            # Publish the replacement in one commit so searches can use the previous build.
            writer.mergetype = CLEAR
            for page_id, card in load_documents(connection):
                words = card_words(card)
                writer.add_document(page_id=page_id, page_rank=ranks[page_id],
                                    length=len(words), Text=words)

        print('Index created with', search_db.doc_count(), 'records.')
        search_db.close()


def search_index(query_text, mode='AND', limit=5):
    # open the index and search for the keywords
    terms = [token.text for token in analyzer(query_text)]
    if not terms or not index.exists_in(INDEX_DIR):
        return []

    # choose how to combine the keywords
    group = AndGroup if mode == 'AND' else OrGroup
    keywords = list(dict.fromkeys(terms))
    search_db = index.open_dir(INDEX_DIR)
    parser = QueryParser('Text', schema=search_db.schema, group=group, plugins=[])
    query = parser.parse(' '.join(keywords))

    with search_db.searcher() as searcher:
        # get all matches first so BM25 and PageRank can rank them
        results = searcher.search(query, limit=None, scored=False)
        if not results:
            return []

        scorer = BM_25(searcher, results)
        scores = scorer.bm25(' '.join(terms), limit)

    search_db.close()
    return [page_id for page_id, score, page_rank in scores]


def find_cards(connection, text, mode='AND'):
    if text:
        page_ids = search_index(text, mode)
        if page_ids:
            # Keep the ranked order when loading the five card records.
            rows = connection.execute("""
                SELECT data FROM unnest(%s::bigint[]) WITH ORDINALITY AS hits(page_id, position)
                JOIN parsed_cards USING (page_id)
                ORDER BY position
            """, (page_ids,)).fetchall()
            return [row[0] for row in rows]

    # Browse the catalog or look up a partial name that has no keyword hits.
    rows = connection.execute("""
        SELECT data FROM parsed_cards
        WHERE strpos(lower(coalesce(data->>'name', '')), lower(%s)) > 0
        ORDER BY page_id LIMIT 5
    """, (text,)).fetchall()
    return [row[0] for row in rows]


def get_card_details(connection, card):
    details = card.copy()
    details['evolution_line'] = get_card_evolutions(connection, card)
    details['decklists'] = get_card_decklists(connection, card)
    return details


if __name__ == '__main__':
    build_index()
