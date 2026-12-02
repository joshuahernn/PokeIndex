import requests # requests import is able to take care of the TCP connection and do HTTP get, the server sends us an HTTP responses, and the body of that response contains HTML.
from bs4 import BeautifulSoup
import pandas as pd
from urllib.parse import urljoin, urlparse, urlsplit, urlunsplit, parse_qsl, urlencode
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
import os
import time
import signal

import crawl_storage
from parsers import parsing_pkmncards
from parsers import parsing_limitlesstcg
from database import get_connection


SEEDS = {
    'pricecharting': ['https://www.pricecharting.com/category/pokemon-cards'],
    'pkmncards': ['https://pkmncards.com/sets/'],
    'limitless': [
        'https://limitlesstcg.com/cards',
        'https://limitlesstcg.com/decks',
        'https://limitlesstcg.com/tournaments'
    ]
}

HOSTS = {
    'pricecharting': 'www.pricecharting.com',
    'pkmncards': 'pkmncards.com',
    'limitless': 'limitlesstcg.com'
}


def check_robots(base_url, path, robots_cache):

    robots_url = base_url + "/robots.txt"

    if base_url in robots_cache:  # if we have already gotten the domain's robot.txt
        lines = robots_cache[base_url]  # use the rules already saved

    else:
        try:
            response = requests.get(robots_url, timeout=5)

        # catch errors to prevent crashes
        except requests.exceptions.Timeout:
            print("robots.txt timed out:", robots_url)
            return False

        except requests.exceptions.ConnectionError:
            print("Could not connect to robots.txt:", robots_url)
            return False

        except requests.exceptions.InvalidURL:
            print("Invalid robots.txt URL:", robots_url)
            return False

        if response.status_code != 200:
            print("Could not read robots.txt")
            return False

        lines = response.text.splitlines()
        robots_cache[base_url] = lines # store robot.txt into cache

    reading_rules = False

    for line in lines:
        line = line.strip()

        if line.lower() == "user-agent: *": # all web crawlers
            reading_rules = True

        elif line.lower().startswith("user-agent:"):
            reading_rules = False

        elif reading_rules and line.lower().startswith("disallow:"):
            disallowed_path = line.split(":", 1)[1].strip() # take each disallowed paths

            if disallowed_path and path.startswith(disallowed_path): # check path for disallowed paths
                return False

    return True


def normalize_url(url):

    try:
        parts = urlsplit(url)
        host = parts.hostname
        port = parts.port
        if parts.scheme not in ('http', 'https') or host is None:
            return None
        if parts.username is not None or parts.password is not None:
            return None
        if port is not None and port not in (80, 443):
            return None

        aliases = {
            'pricecharting.com': 'www.pricecharting.com',
            'www.pkmncards.com': 'pkmncards.com',
            'www.limitlesstcg.com': 'limitlesstcg.com'
        }
        host = aliases.get(host, host)

        path = parts.path or '/'
        if '\\' in path or '/..' in path or '/./' in path:
            return None
        if any(value in path.lower() for value in ('%2f', '%5c', '%2e')):
            return None

        if host == 'pkmncards.com' and '.' not in path.rsplit('/', 1)[-1]:
            path = path.rstrip('/') + '/'
        elif host in HOSTS.values() and host != 'pkmncards.com' and path != '/':
            path = path.rstrip('/')

        query = [(key, value) for key, value in parse_qsl(parts.query, keep_blank_values=True, max_num_fields=30)
                 if not key.lower().startswith('utm_') and key.lower() not in ('fbclid', 'gclid', 'ref')]
        query.sort()
        scheme = 'https' if host in HOSTS.values() else parts.scheme
        new_url = urlunsplit((scheme, host, path, urlencode(query), ''))

        if len(new_url.encode('utf-8')) <= 1800:
            return new_url

    except (ValueError, AttributeError):
        return None

    return None


def allowed_url(url, sources):

    parsed_url = urlparse(url)
    host = parsed_url.hostname
    path = parsed_url.path.lower()

    if 'pkmncards' in sources and host == HOSTS['pkmncards']:
        return True

    if 'limitless' in sources and host == HOSTS['limitless']:
        return True

    if 'pricecharting' in sources and host == HOSTS['pricecharting']:
        if path == '/category/pokemon-cards':
            return True
        return path.startswith('/console/pokemon-') or path.startswith('/game/pokemon-')

    return False


def save_text(r): #

    soup = BeautifulSoup(r.text, 'lxml')

    main = soup.find("main") # main body of html

    if main:
        readable_html = main.get_text(" ", strip=True)
    elif soup.body:
        readable_html = soup.body.get_text(" ", strip=True) # if there is no main body, just pull all text
    else:
        readable_html = soup.get_text(" ", strip=True)

    # card galleries sometimes keep the card names in image labels
    for image in soup.find_all('img', alt=True):
        label = image.get('alt', '').strip()
        if label and label not in readable_html:
            readable_html = (readable_html + ' ' + label).strip()

    if not readable_html and soup.body:
        readable_html = soup.body.get_text(" ", strip=True)

    readable_url = r.url
    return readable_url, readable_html, soup


def create_adj_table(visited, connections):

    url_index = {}

    for i in range(len(visited)): # row and column belong for each URL
        url_index[visited[i]] = i

    matrix = [] # create an empty adjacency matrix filled with zeros

    for i in range(len(visited)):
        row = []
        for j in range(len(visited)):
            row.append(0) # set 0 for every url
        matrix.append(row)

    for connection in connections:  # go through each connection between pages
        current_url = connection[0]
        new_url = connection[1]

        if current_url in url_index and new_url in url_index:  # only record connections between visited pages
            current_index = url_index[current_url]
            new_index = url_index[new_url]
            matrix[current_index][new_index] = 1 # if there is a path from the page of that origin, 1

    return matrix


def fill_table(url, text): # export url and text to csv

    collected_rows = []
    collected_rows.append({
        "URL": url,
        "Text": text
    })

    df = pd.DataFrame(collected_rows)
    df.to_csv(
        'output.csv',
        mode='a',
        header=not os.path.exists('output.csv'),
        index=False
    )


def save_adj_table(visited_urls, matrix): # export adjancent matrix to csv

    collected_rows = []

    for i in range(len(visited_urls)):
        row = {
            "URL": visited_urls[i]
        }
        for j in range(len(visited_urls)):
            row[str(j)] = matrix[i][j]
        collected_rows.append(row)

    df = pd.DataFrame(collected_rows)
    df.to_csv("adjacency.csv", index=False)


def save_page(r, sources):

    # retry empty responses without counting them as saved pages
    if not r.text.strip():
        page = {}

        page['state'] = 'retry'
        page['status'] = r.status_code
        page['error'] = 'Empty HTML response'

        return page

    url, text, soup = save_text(r)
    links = []
    new_urls = []
    seen = set()

    # grab links from this new page, add new ones to queue
    for link in soup.find_all("a"):
        href = link.get("href")
        if href is not None:
            new_url = normalize_url(urljoin(url, href))
            if new_url is not None and new_url not in seen:
                seen.add(new_url)
                links.append(new_url)
                if allowed_url(new_url, sources):
                    new_urls.append((new_url, urlparse(new_url).hostname))

    card = None
    card_error = None
    host = urlparse(url).hostname
    if host == HOSTS['pkmncards']:
        parser = parsing_pkmncards
    elif host == HOSTS['limitless']:
        parser = parsing_limitlesstcg
    else:
        parser = None

    if parser is not None and parser.canonical_card_url(url) is not None:
        try:
            card = parser.parse_card(soup, url)
        except Exception as error:
            print("Could not parse card:", url, error)
            card_error = str(error)

    title = ''
    if soup.title:
        title = soup.title.get_text(' ', strip=True)

    # remove null characters before saving to PostgreSQL
    text = text.replace('\x00', '')
    html = r.text.replace('\x00', '')

    # prepare the page for saving, even if its readable text is empty
    page = {}

    page['state'] = 'completed'
    page['status'] = r.status_code
    page['title'] = title
    page['text'] = text
    page['html'] = html
    page['links'] = links
    page['new_urls'] = new_urls
    page['card'] = card
    page['error'] = card_error

    return page


def retry_delay(value):

    # Retry-After can be a number of seconds or an HTTP date
    try:
        return max(5, int(value))
    except (TypeError, ValueError):
        pass

    try:
        retry_at = parsedate_to_datetime(value)
        if retry_at.tzinfo is None:
            retry_at = retry_at.replace(tzinfo=timezone.utc)

        seconds = (retry_at - datetime.now(timezone.utc)).total_seconds()
        return max(0, seconds)

    except (TypeError, ValueError, OverflowError):
        return 30


def redirect_urls(robots_cache, connection, job, max_pages, sources, delay, stop_requested):

    pages_checked = crawl_storage.counts(connection, job)['saved']
    hosts = [HOSTS[source] for source in sources]
    host_index = 0
    print("Pages already saved:", pages_checked)

    # go through the queue, check robots.txt, and stop at the page limit
    while pages_checked < max_pages and not stop_requested['stop']:

        row = None
        for i in range(len(hosts)):
            host = hosts[(host_index + i) % len(hosts)]
            row = crawl_storage.claim_next(connection, job, host)
            if row is not None:
                host_index = (host_index + i + 1) % len(hosts)
                break

        if row is None:
            remaining = crawl_storage.seconds_until_ready(connection, job)
            if remaining is None:
                print("No more URLs left in the queue.")
                break
            time.sleep(min(max(remaining, 0.1), 1))
            continue

        next_url = row['url']
        parsed_url = urlparse(next_url)
        base_url = parsed_url.scheme + "://" + parsed_url.netloc
        path = parsed_url.path or '/'

        # start with a failed result until we know what happened
        page = {}

        page['state'] = 'failed'
        page['status'] = None
        page['error'] = None

        # skip URLs outside the websites we are crawling
        if not allowed_url(next_url, sources):
            page['state'] = 'skipped'
            page['error'] = 'URL is outside the crawl scope'

        elif not check_robots(base_url, path, robots_cache):
            print("robots.txt does not allow:", next_url)
            page['state'] = 'skipped'
            page['error'] = 'Not allowed by robots.txt'

        else:
            print("Redirecting to:", next_url)

            # grab the page, get the text, and fill the table
            try:
                r = requests.get(next_url, timeout=10, allow_redirects=False,
                                 headers={'User-Agent': 'PokeIndex-CourseCrawler/1.0'})
                page['status'] = r.status_code

                if r.status_code == 200:
                    if 'html' in r.headers.get('Content-Type', 'text/html').lower():
                        print("Successfully connected to:", r.url)
                        page = save_page(r, sources)
                    else:
                        # skip files that are not HTML pages
                        page['state'] = 'skipped'
                        page['error'] = 'Not an HTML page'

                elif r.status_code in (301, 302, 303, 307, 308):
                    # skip the redirect response and queue its destination
                    page['state'] = 'skipped'
                    page['error'] = 'Redirect'
                    page['new_urls'] = []
                    location = r.headers.get('Location')
                    if location:
                        new_url = normalize_url(urljoin(next_url, location))
                        if new_url is not None:
                            page['redirect_url'] = new_url
                            if allowed_url(new_url, sources):
                                page['new_urls'].append((new_url, urlparse(new_url).hostname))

                elif r.status_code in (408, 429, 500, 502, 503, 504):
                    # try again after a temporary HTTP problem
                    page['state'] = 'retry'
                    page['error'] = 'HTTP ' + str(r.status_code)

                    retry_after = r.headers.get('Retry-After', '5')
                    page['retry_after'] = retry_delay(retry_after)

                else:
                    # other HTTP errors are marked as failed
                    page['state'] = 'failed'
                    page['error'] = 'HTTP ' + str(r.status_code)

            # error checks so we don't crash
            except requests.exceptions.Timeout:
                print("URL timed out:", next_url)
                page['state'] = 'retry'
                page['error'] = 'Timeout'

            except requests.exceptions.ConnectionError:
                print("Connection failed:", next_url)
                page['state'] = 'retry'
                page['error'] = 'Connection error'

            except requests.exceptions.InvalidURL:
                print("Invalid URL:", next_url)
                page['state'] = 'failed'
                page['error'] = 'Invalid URL'

            except requests.exceptions.RequestException as error:
                print("Request failed:", next_url, error)
                page['state'] = 'retry'
                page['error'] = str(error)[:500]

        if page['state'] == 'retry':
            # increase the wait after each attempt, up to 300 seconds
            retry_seconds = 5 * (2 ** (row['attempts'] - 1))
            retry_seconds = min(retry_seconds, 300)

            # use the server's wait time if it is longer
            server_wait = page.get('retry_after', 0)
            page['retry_after'] = max(retry_seconds, server_wait)

        # save each result so the crawler can resume from the database
        with connection.transaction():
            added = crawl_storage.save_result(connection, job, next_url, page, 3)

        if added:
            pages_checked += 1
            fill_table(next_url, page['text'])
            if pages_checked % 100 == 0:
                print("Pages saved:", pages_checked)

        time.sleep(delay)

    print("Crawl stopped. Total pages saved:", pages_checked)
    print("Run the crawler again to continue with the same database queue.")

    # create the matrix and save it to the csv
    # For 100,000 pages, links are kept in the database instead of making a huge matrix.
    return crawl_storage.counts(connection, job)


def main():

    robots_cache = {}
    max_pages = 100000
    job_name = 'pokemon-100k'
    delay = 1
    sources = list(SEEDS)
    stop_requested = {'stop': False}

    def stop_crawl(signum, frame):
        print("\nStopping after the current page is saved...")
        stop_requested['stop'] = True

    signal.signal(signal.SIGINT, stop_crawl)
    signal.signal(signal.SIGTERM, stop_crawl)

    with get_connection() as connection:
        connection.autocommit = True
        crawl_storage.initialize(connection)
        settings = {'sources': sorted(sources), 'scope_version': 2}
        job = crawl_storage.start_job(connection, job_name, settings)

        def allow_saved_link(url):
            return allowed_url(url, sources)

        crawl_storage.recover_links(connection, job, settings, allow_saved_link)

        # start from the seed URLs instead of asking for one URL
        queue = []
        for source in sources:
            for url in SEEDS[source]:
                url = normalize_url(url)
                if url is not None and allowed_url(url, sources):
                    queue.append((url, urlparse(url).hostname))

        crawl_storage.enqueue(connection, job, queue)
        redirect_urls(robots_cache, connection, job, max_pages, sources, delay, stop_requested)


if __name__ == "__main__":
    main()

'''
When crawling, you need to collect multiple things.
1. First, the raw text of the page.  This means you don’t want the entire HTML file, but rather, just the important bits of text.
2. Second, the URL of the page you got the URL from. You will need the URL to make sure you don’t crawl the same page twice. You will also need the URL to ensure you can retrieve the original page again.
3. Finally, when crawling, keep an adjacency matrix so you know which pages link to others. This will be directed, as a page might point to another, but not visa versa.
'''
