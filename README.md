# ![PokeIndex](docs/banner.png)

PokeIndex is a search engine for Pokémon trading cards. You can find a card by its name, set, or even an attack you remember. We crawled **100,000+ pages** and indexed **20,888 card records**.

**Python · PostgreSQL · Whoosh · FastAPI · React · Docker**

![A Pikachu search narrowed to competitive decks, followed by Pikachu #052 and its evolution, Raichu #053](docs/demo.gif)

*The Competitive decks filter narrows a Pikachu search to five results. Open Pikachu #052 from Lost Origin to see its decklist and follow the link to Raichu #053.*

## Features

- Search by name, set, card number, or attack. Use **Advanced search** to combine filters for type, stage, rarity, weakness, and set.
- Use **$** and **Competitive decks** together to find cards with both saved prices and tournament decklists.
- Open a card to see its artwork, stats, and attacks. Follow its evolution links or see how many copies a player used in a deck.

## Data sources

| Source | What we use it for |
| --- | --- |
| [PkmnCards](https://pkmncards.com/) | Card details, artwork links, and evolutions |
| [Limitless TCG](https://limitlesstcg.com/) | Card details and tournament decklists |
| [PriceCharting](https://www.pricecharting.com/category/pokemon-cards) | Graded and ungraded prices at the time of collection |

## How it works

1. Our crawler saves each page's HTML and outgoing links in PostgreSQL.
2. Separate parsers for PkmnCards and Limitless TCG turn different HTML layouts into the same set of card fields.
3. Whoosh builds an inverted index that maps each word to the cards that contain it.
4. Whoosh returns unscored matches. Our [custom BM25 scorer](https://github.com/joshuahernn/PokeIndex/blob/main/backend/bm25.py) ranks them using how often each search term appears on a card, how common it is across the catalog, and the length of the card's text.
5. Our [PageRank implementation](https://github.com/joshuahernn/PokeIndex/blob/main/backend/page_rank.py) scores pages using the saved links when we build the index. We use those scores only to break BM25 ties.
6. FastAPI sends the ranked cards to React, which displays them in the catalog.

## Run locally

With Docker running, create a `.env` file in the project root and set a database password.

```env
POSTGRES_PASSWORD=your_password
```

```sh
docker compose up --build -d
```

The full database and search index are maintained privately. This repository includes 200 sample pages for testing the parsers locally.

The [catalog](http://localhost:5173) and [API docs](http://localhost:8000/docs) run locally. A fresh setup starts with an empty database. To populate the catalog, [collect and index data](#collect-and-index-data).

### Try the parsers without crawling

```sh
docker compose exec backend python tests/test_parsers.py
```

This reads 200 saved HTML pages and rewrites `backend/Sample/parsedoutput.csv` with 200 card records. The current parsers add two columns, `supertype` and `subtype`. This test only writes a CSV and leaves the database untouched.

### Collect and index data

```sh
docker compose exec backend python webCrawler.py
```

The crawler creates the database tables and automatically parses PkmnCards and Limitless TCG card pages as it goes. Once it has saved some cards, press Ctrl+C to stop. Run the same command to resume.

Build the search index, calculate PageRank, and link saved decklists to cards.

```sh
docker compose exec backend python card_index.py
docker compose exec backend python card_decklists.py
```

Pricing uses an optional file at `backend/Sample/pricecharting_sample.csv`. Without it, card search still works, prices are unavailable, and the **$** filter returns no matches.
