from urllib.parse import urlsplit
from psycopg.types.json import Jsonb

from import_cards import CREATE_TABLE, UPSERT, to_record


def initialize(connection):

    # keep the pages imported from the CSV and add the crawler's extra fields
    with connection.transaction():

        connection.execute("""
            CREATE TABLE IF NOT EXISTS pages (
                id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
                url TEXT NOT NULL UNIQUE,
                plain_text TEXT NOT NULL
            )
        """)

        connection.execute("""
            ALTER TABLE pages
                ADD COLUMN IF NOT EXISTS title TEXT,
                ADD COLUMN IF NOT EXISTS html TEXT,
                ADD COLUMN IF NOT EXISTS status_code INTEGER,
                ADD COLUMN IF NOT EXISTS content_type TEXT,
                ADD COLUMN IF NOT EXISTS fetched_at TIMESTAMPTZ
        """)

        connection.execute("""
            CREATE TABLE IF NOT EXISTS crawl_jobs (
                id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
                name TEXT NOT NULL UNIQUE,
                settings JSONB NOT NULL,
                created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
            )
        """)

        connection.execute("""
            CREATE TABLE IF NOT EXISTS crawl_queue (
                job_id INTEGER NOT NULL REFERENCES crawl_jobs(id),
                url TEXT NOT NULL,
                host TEXT NOT NULL,
                state TEXT NOT NULL DEFAULT 'pending'
                    CHECK (state IN ('pending', 'running', 'completed', 'failed', 'skipped')),
                attempts INTEGER NOT NULL DEFAULT 0,
                next_try TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                last_error TEXT,
                status_code INTEGER,
                PRIMARY KEY (job_id, url)
            )
        """)

        connection.execute("""
            CREATE INDEX IF NOT EXISTS crawl_queue_ready
            ON crawl_queue (job_id, host, next_try, url)
            WHERE state = 'pending'
        """)

        connection.execute("""
            CREATE TABLE IF NOT EXISTS crawl_hosts (
                job_id INTEGER NOT NULL REFERENCES crawl_jobs(id),
                host TEXT NOT NULL,
                next_request_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                PRIMARY KEY (job_id, host)
            )
        """)

        connection.execute("""
            CREATE TABLE IF NOT EXISTS crawl_pages (
                job_id INTEGER NOT NULL REFERENCES crawl_jobs(id),
                page_id BIGINT NOT NULL REFERENCES pages(id),
                PRIMARY KEY (job_id, page_id)
            )
        """)

        connection.execute("""
            CREATE TABLE IF NOT EXISTS page_links (
                source_page_id BIGINT NOT NULL REFERENCES pages(id),
                target_url TEXT NOT NULL,
                PRIMARY KEY (source_page_id, target_url)
            )
        """)

        connection.execute("""
            CREATE TABLE IF NOT EXISTS page_redirects (
                url TEXT PRIMARY KEY,
                target_url TEXT NOT NULL,
                status_code INTEGER
            )
        """)

        connection.execute("""
            CREATE TABLE IF NOT EXISTS parsed_cards (
                page_id BIGINT PRIMARY KEY REFERENCES pages(id),
                data JSONB NOT NULL
            )
        """)
        connection.execute(CREATE_TABLE)

        connection.execute("""
            INSERT INTO crawl_hosts (job_id, host)
            SELECT DISTINCT job_id, host FROM crawl_queue
            ON CONFLICT (job_id, host) DO NOTHING
        """)


def start_job(connection, name, settings):

    with connection.transaction():

        connection.execute("""
            INSERT INTO crawl_jobs (name, settings)
            VALUES (%s, %s)
            ON CONFLICT (name) DO NOTHING
        """, (name, Jsonb(settings)))

        result = connection.execute(
            "SELECT id, settings FROM crawl_jobs WHERE name = %s", (name,)
        )
        row = result.fetchone()
        job = row[0]
        previous = row[1]

        # allow old jobs to update their crawl scope from version 1 to version 2
        old_settings = previous.copy()
        old_settings['scope_version'] = 2

        if previous != settings:
            if previous.get('scope_version') != 1 or old_settings != settings:
                raise ValueError("This job has different settings. Use a new job name.")

        # only one program should manage a job's queue at a time
        result = connection.execute("""
            SELECT pg_try_advisory_lock(
                hashtext(current_schema() || ':pokeindex-crawler'), %s
            )
        """, (job,))

        if result.fetchone()[0] is False:
            raise ValueError("This crawl job is already running.")

        # older crawler runs skipped galleries with no text; give those pages another try
        connection.execute("""
            UPDATE crawl_queue
            SET state = 'pending', attempts = GREATEST(attempts - 1, 0),
                next_try = NOW(), last_error = NULL
            WHERE job_id = %s AND state = 'skipped'
                AND last_error IN ('Empty page text', 'No readable HTML body')
        """, (job,))

        # an interrupted request can be fetched again when the job resumes
        connection.execute("""
            UPDATE crawl_queue
            SET state = 'pending', attempts = GREATEST(attempts - 1, 0),
                next_try = NOW()
            WHERE job_id = %s AND state = 'running'
        """, (job,))

    return job


def recover_links(connection, job, settings, allow_url):

    # finish the scope upgrade only after its previously discovered links are queued
    result = connection.execute(
        "SELECT settings FROM crawl_jobs WHERE id = %s", (job,)
    )
    previous = result.fetchone()[0]

    if previous == settings:
        return 0

    old_settings = previous.copy()
    old_settings['scope_version'] = 2

    if previous.get('scope_version') != 1 or old_settings != settings:
        raise ValueError("Cannot resume a job with different settings.")

    count = 0
    urls = []

    with connection.transaction():

        with connection.cursor(name='recover_crawl_links') as cursor:
            cursor.execute("""
                SELECT DISTINCT page_links.target_url
                FROM page_links
                JOIN crawl_pages ON crawl_pages.page_id = page_links.source_page_id
                WHERE crawl_pages.job_id = %s
            """, (job,))

            for row in cursor:
                url = row[0]

                if allow_url(url):
                    urls.append((url, urlsplit(url).hostname))
                    count += 1

                if len(urls) >= 500:
                    enqueue(connection, job, urls)
                    urls = []

        enqueue(connection, job, urls)
        connection.execute(
            "UPDATE crawl_jobs SET settings = %s WHERE id = %s",
            (Jsonb(settings), job)
        )

    return count


def enqueue(connection, job, urls):

    # the unique key prevents two links from scheduling the same URL twice
    if len(urls) == 0:
        return

    rows = []
    hosts = []
    seen = set()

    for url, host in urls:
        rows.append((job, url, host))
        if host not in seen:
            seen.add(host)
            hosts.append((job, host))

    with connection.transaction():
        with connection.cursor() as cursor:
            cursor.executemany("""
                INSERT INTO crawl_hosts (job_id, host)
                VALUES (%s, %s)
                ON CONFLICT (job_id, host) DO NOTHING
            """, hosts)

            cursor.executemany("""
                INSERT INTO crawl_queue (job_id, url, host)
                VALUES (%s, %s, %s)
                ON CONFLICT (job_id, url) DO NOTHING
            """, rows)


def claim_next(connection, job, host):

    with connection.transaction():

        result = connection.execute("""
            SELECT crawl_queue.url, crawl_queue.attempts
            FROM crawl_queue
            JOIN crawl_hosts ON crawl_queue.job_id = crawl_hosts.job_id
                AND crawl_queue.host = crawl_hosts.host
            WHERE crawl_queue.job_id = %s AND crawl_queue.host = %s
                AND crawl_queue.state = 'pending'
                AND crawl_queue.next_try <= NOW()
                AND crawl_hosts.next_request_at <= NOW()
            ORDER BY crawl_queue.next_try, crawl_queue.url
            LIMIT 1
            FOR UPDATE OF crawl_queue
        """, (job, host))

        row = result.fetchone()

        if row is None:
            return None

        url = row[0]
        attempts = row[1] + 1

        connection.execute("""
            UPDATE crawl_queue
            SET state = 'running', attempts = %s
            WHERE job_id = %s AND url = %s
        """, (attempts, job, url))

    return {'url': url, 'attempts': attempts}


def counts(connection, job):

    totals = {
        'pending': 0,
        'running': 0,
        'completed': 0,
        'failed': 0,
        'skipped': 0,
        'saved': 0
    }

    result = connection.execute("""
        SELECT state, COUNT(*) FROM crawl_queue
        WHERE job_id = %s
        GROUP BY state
    """, (job,))

    for row in result.fetchall():
        totals[row[0]] = row[1]

    result = connection.execute(
        "SELECT COUNT(*) FROM crawl_pages WHERE job_id = %s", (job,)
    )
    totals['saved'] = result.fetchone()[0]

    return totals


def save_result(connection, job, requested, page, max_attempts):

    if isinstance(requested, dict):
        requested = requested['url']

    state = page.get('state', 'failed')
    status = page.get('status')
    error = page.get('error')
    added = False

    # save the result and the queue change together, or neither is saved
    with connection.transaction():

        result = connection.execute("""
            SELECT attempts, host, state FROM crawl_queue
            WHERE job_id = %s AND url = %s
            FOR UPDATE
        """, (job, requested))
        queued = result.fetchone()

        if queued is None or queued[2] != 'running':
            raise ValueError("This URL was not taken from the queue: " + requested)

        if state == 'completed':

            # a URL that now returns a page is no longer a redirect
            connection.execute(
                "DELETE FROM page_redirects WHERE url = %s", (requested,)
            )

            # save the page's text and HTML even if the text is empty
            result = connection.execute("""
                INSERT INTO pages (
                    url, plain_text, title, html, status_code,
                    content_type, fetched_at
                )
                VALUES (%s, %s, %s, %s, %s, %s, NOW())
                ON CONFLICT (url) DO UPDATE SET
                    plain_text = EXCLUDED.plain_text,
                    title = EXCLUDED.title,
                    html = EXCLUDED.html,
                    status_code = EXCLUDED.status_code,
                    content_type = EXCLUDED.content_type,
                    fetched_at = EXCLUDED.fetched_at
                RETURNING id
            """, (
                page.get('url', requested), page.get('text', ''),
                page.get('title'), page.get('html'), status,
                page.get('content_type', 'text/html')
            ))
            page_id = result.fetchone()[0]

            # store only links that actually exist, instead of an N by N matrix
            connection.execute(
                "DELETE FROM page_links WHERE source_page_id = %s", (page_id,)
            )

            links = []
            for url in page.get('links', []):
                links.append((page_id, url))

            if len(links) > 0:
                with connection.cursor() as cursor:
                    cursor.executemany("""
                        INSERT INTO page_links (source_page_id, target_url)
                        VALUES (%s, %s)
                        ON CONFLICT DO NOTHING
                    """, links)

            card = page.get('card')

            if card is not None:
                connection.execute("""
                    INSERT INTO parsed_cards (page_id, data)
                    VALUES (%s, %s)
                    ON CONFLICT (page_id) DO UPDATE SET data = EXCLUDED.data
                """, (page_id, Jsonb(card)))
                if card.get('id') and card.get('name'):
                    connection.execute(UPSERT, to_record(card))

            result = connection.execute("""
                INSERT INTO crawl_pages (job_id, page_id)
                VALUES (%s, %s)
                ON CONFLICT DO NOTHING
                RETURNING page_id
            """, (job, page_id))
            added = result.fetchone() is not None

        if page.get('redirect_url') is not None:
            connection.execute("""
                INSERT INTO page_redirects (url, target_url, status_code)
                VALUES (%s, %s, %s)
                ON CONFLICT (url) DO UPDATE SET
                    target_url = EXCLUDED.target_url,
                    status_code = EXCLUDED.status_code
            """, (requested, page['redirect_url'], status))

        enqueue(connection, job, page.get('new_urls', []))

        if state == 'retry':
            delay = max(float(page.get('retry_after', 1)), 0)

            # a rate limit applies to the whole host, even after a restart
            if status in (429, 503):
                connection.execute("""
                    UPDATE crawl_hosts
                    SET next_request_at = GREATEST(
                        next_request_at, NOW() + %s * INTERVAL '1 second'
                    )
                    WHERE job_id = %s AND host = %s
                """, (delay, job, queued[1]))

            if queued[0] < max_attempts:
                connection.execute("""
                    UPDATE crawl_queue
                    SET state = 'pending',
                        next_try = NOW() + %s * INTERVAL '1 second',
                        last_error = %s, status_code = %s
                    WHERE job_id = %s AND url = %s
                """, (delay, error, status, job, requested))
                return False

            state = 'failed'

        if state not in ('completed', 'skipped', 'failed'):
            raise ValueError("Unknown crawl result: " + state)

        connection.execute("""
            UPDATE crawl_queue
            SET state = %s, last_error = %s, status_code = %s
            WHERE job_id = %s AND url = %s
        """, (state, error, status, job, requested))

    return added


def seconds_until_ready(connection, job):

    # check the next URL for each host using the ready index, not the whole queue
    result = connection.execute("""
        SELECT EXTRACT(EPOCH FROM (MIN(GREATEST(
            pending.next_try, crawl_hosts.next_request_at
        )) - NOW()))
        FROM crawl_hosts
        JOIN LATERAL (
            SELECT next_try FROM crawl_queue
            WHERE crawl_queue.job_id = crawl_hosts.job_id
                AND crawl_queue.host = crawl_hosts.host
                AND state = 'pending'
            ORDER BY next_try, url
            LIMIT 1
        ) AS pending ON TRUE
        WHERE crawl_hosts.job_id = %s
    """, (job,))

    seconds = result.fetchone()[0]

    if seconds is None:
        return None

    return max(float(seconds), 0)
