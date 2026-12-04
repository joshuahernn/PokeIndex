from array import array

import numpy as np
from scipy.sparse import csr_matrix


def load_links(connection):
    # Use each saved page only once. A redirected URL leads to the same page.
    pages = connection.execute('SELECT id, url FROM pages ORDER BY id').fetchall()
    page_ids = [page_id for page_id, url in pages]
    positions = {url: i for i, (page_id, url) in enumerate(pages)}
    source_positions = {page_id: i for i, page_id in enumerate(page_ids)}
    redirects = dict(connection.execute('SELECT url, target_url FROM page_redirects'))

    for url in redirects:
        target = url
        seen = set()
        while target in redirects and target not in positions and target not in seen:
            seen.add(target)
            target = redirects[target]
        if target in positions:
            positions[url] = positions[target]

    outgoing = np.zeros(len(pages), dtype=np.intp)
    targets = array('i')

    # Check which saved pages link to each other, one source page at a time.
    with connection.cursor(name='pagerank_links', binary=True) as cursor:
        cursor.itersize = 256
        cursor.execute("""
            SELECT source_page_id, array_agg(target_url)
            FROM page_links
            GROUP BY source_page_id
            ORDER BY source_page_id
        """)

        for page_id, urls in cursor:
            links = {positions[url] for url in urls if url in positions}
            outgoing[source_positions[page_id]] = len(links)
            targets.extend(links)

    return page_ids, outgoing, np.frombuffer(targets, dtype=np.intc)


def rank_results(outgoing, targets):
    count = len(outgoing)

    if count == 0:
        return []

    # check which pages link to each other.
    # Each row starts where the previous page's list of links ends.
    row_starts = np.append(0, np.cumsum(outgoing))
    matrix = csr_matrix((np.ones(len(targets)), targets, row_starts), shape=(count, count))

    # divide each row by its number of outgoing links.
    # uniform[i] is the amount row i gives to every page.
    uniform = np.zeros(count)
    for i in range(count):
        if outgoing[i] == 0:
            uniform[i] = 1 / count
        else:
            start, end = row_starts[i:i + 2]
            matrix.data[start:end] /= outgoing[i]

    # run PageRank 20 times with damping of 0.9.
    matrix = matrix * 0.9
    uniform = uniform * 0.9 + 0.1 / count
    scores = np.full(count, 1 / count)

    for i in range(20):
        scores = scores @ matrix + np.dot(scores, uniform)

    return scores


def build_page_ranks(connection):
    page_ids, outgoing, targets = load_links(connection)
    scores = rank_results(outgoing, targets)
    return dict(zip(page_ids, map(float, scores)))
