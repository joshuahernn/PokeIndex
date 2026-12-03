# ![PokeIndex](docs/banner.png)

PokeIndex turns Pokémon trading card pages into a searchable catalog. A name like *Pikachu* can refer to dozens of printings. The catalog keeps each card's set, number, attacks, and artwork URL together so a search result can point to a specific printing.

**Python · Beautiful Soup · PostgreSQL · FastAPI · React · Docker Compose**

The team's local database holds **100,075 saved pages** and **20,888 parsed card records**. On `main`, you can run both parsers against 200 saved HTML pages and inspect the results. Card search and detail endpoints are in [catalog PR #6](https://github.com/joshuahernn/PokeIndex/pull/6). The React search form is awaiting integration.

## What the parsers produce

PkmnCards and Limitless TCG describe cards using different HTML layouts. Both parsers produce the same 20 fields, including a source URL and structured attacks with names, energy costs, damage, and rules text. These two rows come from the [included sample](backend/Sample/parsedoutput.csv).

| Source | Card | Set and number | HP | Attacks |
| --- | --- | --- | ---: | --- |
| PkmnCards | Cubone | Jungle #50 | 40 | Snivel, Rage |
| Limitless TCG | Pikachu | Ascended Heroes #55 | 70 | Tail Smack, Tiny Bolt |

## From crawl to catalog

- **Resume a crawl.** PostgreSQL tracks each URL under a crawl job. A unique key on the job and URL prevents duplicate queue entries. After an interruption, the crawler returns in-flight requests to the queue. A per-host retry time survives restarts when a site rate-limits requests. [Queue and storage code](backend/crawl_storage.py)
- **Keep the source material.** The crawler saves raw HTML and readable text in `pages`, including galleries with little text. It stores each discovered link as a source page and target URL in `page_links`, so storage grows with the links observed. Crawl sources include PkmnCards, Limitless TCG, and the Pokémon section of PriceCharting. [Crawler](backend/webCrawler.py)
- **Extract card details.** Recognized PkmnCards and Limitless card pages go through their respective parsers. Each result is stored as JSONB in `parsed_cards`, linked to its original page. Keeping the HTML makes it possible to revisit a page when a parser changes. [Parsers](backend/parsers) · [Shared fields](backend/card_schema.py)
- **Look up a printing.** On the catalog branch, `GET /api/cards?q=Pikachu` returns up to five name matches with IDs. `GET /api/cards/{card_id}` returns the full stored record for the selected card. [API implementation](https://github.com/joshuahernn/PokeIndex/blob/b3514b3a71ee56b2457c5a0d4399027f4273f70b/backend/cards_api.py)

## Run locally

From the repository root, create a `.env` file with a `POSTGRES_PASSWORD` value of your choice. Start Docker, then use Docker Compose to launch PostgreSQL, FastAPI, and the React development server.

```sh
docker compose up --build -d
curl -fsS --retry 10 --retry-all-errors --retry-delay 1 http://localhost:8000/api/health/database
```

With the default database name, the health endpoint returns `{"status":"connected","database":"pokeindex"}`. The [FastAPI docs](http://localhost:8000/docs) and [React development UI](http://localhost:5173) run locally. Compose keeps the database in a local volume. The first run creates the database with no crawl data.

### Reproduce the sample

The repository includes 100 saved HTML pages from each card source. This demo reads those files and writes a CSV, so you can try it before running a crawl or importing a database.

```sh
docker compose exec -T backend python tests/test_parsers.py
git diff --exit-code -- backend/Sample/parsedoutput.csv
```

The script prints `Parsed 200 cards.` and rewrites [parsedoutput.csv](backend/Sample/parsedoutput.csv). On a clean checkout, the diff exits successfully with no output when the regenerated records match the committed sample. [Saved HTML input](backend/Sample/output.csv) · [Demo script](backend/tests/test_parsers.py)

## Next steps

Connect the React results list to the catalog API, then evaluate BM25 for card text search and PageRank for the saved link graph. Planned card views include competitive deck appearances, evolution lines, and market prices.
