import { useEffect, useRef, useState } from 'react'
import './App.css'

const API_URL = import.meta.env.VITE_API_URL || ''
const HOLO_RARITIES = ['Holo Rare', 'Ultra Rare', 'Double Rare', 'Secret Rare']
const SUGGESTIONS = ['Pikachu', 'Charizard', 'Keldeo-EX', 'Blastoise', 'Dusknoir']
const EVOLUTION_LINES = [
  {
    name: 'Trapinch Line',
    pokemon: ['Trapinch', 'Vibrava', 'Flygon']
  }, {
    name: 'Charmander Line',
    pokemon: ['Charmander', 'Charmeleon', 'Charizard']
  }, {
    name: 'Duskull Line',
    pokemon: ['Duskull', 'Dusclops', 'Dusknoir']
  }, {
    name: 'Squirtle Line',
    pokemon: ['Squirtle', 'Wartortle', 'Blastoise']
  }
]
const PAGE_SIZE = 40
const PRICE_GRADES = [
  ['ungraded', 'Ungraded'], ['grade_7', 'Grade 7'], ['grade_8', 'Grade 8'],
  ['grade_9', 'Grade 9'], ['grade_9_5', 'Grade 9.5'], ['psa_10', 'PSA 10'],
]

function isHolo(rarity) {
  return HOLO_RARITIES.includes(rarity)
}

// Trainer card_text looks like "Hugh Trainer - Supporter <rules> Illustrated by X"
function trainerText(card) {
  let text = card.card_text || ''
  const prefix = `${card.name} Trainer - ${card.subtype} `
  if (text.startsWith(prefix)) text = text.slice(prefix.length)
  const index = text.lastIndexOf(' Illustrated by ')
  if (index !== -1) text = text.slice(0, index)
  return text
}

function CardModal({ card, onClose, onSelect }) {
  const [details, setDetails] = useState(null)
  const [failed, setFailed] = useState(false)

  useEffect(() => {
    const controller = new AbortController()

    fetch(`${API_URL}/api/cards/${encodeURIComponent(card.id)}`, {
      signal: controller.signal,
    })
      .then((response) => {
        if (!response.ok) throw new Error(response.status)
        return response.json()
      })
      .then(setDetails)
      .catch((err) => {
        if (err.name !== 'AbortError') setFailed(true)
      })

    return () => controller.abort()
  }, [card.id])

  useEffect(() => {
    const onKey = (event) => {
      if (event.key === 'Escape') onClose()
    }
    window.addEventListener('keydown', onKey)
    const previous = document.body.style.overflow
    document.body.style.overflow = 'hidden'

    return () => {
      window.removeEventListener('keydown', onKey)
      document.body.style.overflow = previous
    }
  }, [onClose])

  const info = details || card
  let rulesText = ''
  if (info.supertype === 'Trainer') rulesText = trainerText(info)
  if (info.supertype === 'Energy') rulesText = info.card_text
  const setName = info.set || info.set_name
  const evolutionLine = info.evolution_line
  const decklists = info.decklists
  const priceData = info.pricecharting
  const prices = PRICE_GRADES.filter(([key]) => priceData?.prices_usd?.[key] != null)

  const stats = [
    ['Set', setName && info.set_code ? `${setName} (${info.set_code})` : setName],
    ['Number', info.card_number || card.card_number],
    ['Rarity', info.rarity || card.rarity],
    ['Stage', info.stage],
    ['Type', info.subtype],
    ['Weakness', info.weakness],
    ['Resistance', info.resistance],
    ['Retreat', info.retreat_cost],
    ['Artist', info.artist],
  ].filter(([, value]) => value !== null && value !== undefined && value !== '')

  return (
    <div className="overlay" onClick={onClose}>
      <div
        className="modal"
        role="dialog"
        aria-modal="true"
        aria-label={card.name}
        onClick={(event) => event.stopPropagation()}
      >
        <button className="close" onClick={onClose} aria-label="Close">
          ×
        </button>

        <div className={isHolo(info.rarity) ? 'modal-art holo' : 'modal-art'}>
          <div className="art">
            {info.image_url ? (
              <img
                src={info.image_url}
                alt={`${info.name} (${setName} #${info.card_number})`}
                referrerPolicy="no-referrer"
              />
            ) : (
              <span className="no-image">No image</span>
            )}
          </div>
        </div>

        <div className="modal-info">
          <h2>{card.name}</h2>

          {details && (
            <div className="subtitle">
              {info.supertype && <span className="pill">{info.supertype}</span>}
              {info.hp ? <span className="hp">{info.hp} HP</span> : null}
              {(info.types || []).map((type) => (
                <span className="pill" key={type}>{type}</span>
              ))}
            </div>
          )}

          {!details && !failed && <p className="muted">Loading details...</p>}
          {failed && (
            <p className="muted">Could not load the full card details.</p>
          )}

          {details && (info.attacks || []).length > 0 && (
            <section>
              <h3>Attacks</h3>
              {info.attacks.map((attack, i) => (
                <div className="attack" key={i}>
                  <div className="attack-head">
                    <span className="attack-name">{attack.name}</span>
                    {attack.damage && (
                      <span className="attack-damage">{attack.damage}</span>
                    )}
                  </div>
                  {attack.energy_cost?.length > 0 && (
                    <div className="energy">
                      {attack.energy_cost.map((energy, j) => (
                        <span className="pill" key={j}>
                          {energy}
                        </span>
                      ))}
                    </div>
                  )}
                  {attack.text && <p className="attack-text">{attack.text}</p>}
                </div>
              ))}
            </section>
          )}

          {details && rulesText && (
            <section>
              <h3>Card text</h3>
              <p className="attack-text">{rulesText}</p>
            </section>
          )}

          {details && (
            <dl className="stats">
              {stats.map(([label, value]) => (
                <div key={label}>
                  <dt>{label}</dt>
                  <dd>{value}</dd>
                </div>
              ))}
            </dl>
          )}

          {evolutionLine && (
            <section>
              <h3>Evolutions</h3>
              {evolutionLine.from.length === 0 && evolutionLine.into.length === 0 && (
                <p className="muted">No same-set evolutions found for this card.</p>
              )}
              {['from', 'into'].map((direction) => (
                evolutionLine[direction].length > 0 && (
                  <div key={direction} className="evolution-pokemon">
                    <span>Evolves {direction}</span>
                    {evolutionLine[direction].map((related) => (
                      <button
                        type="button"
                        className="attr"
                        key={related.id}
                        onClick={() => onSelect(related)}
                      >
                        {related.name} #{related.card_number}
                      </button>
                    ))}
                  </div>
                )
              ))}
            </section>
          )}

          {decklists && (
            <section>
              <h3>Competitive decklists</h3>
              {decklists.length === 0 ? (
                <p className="muted">No saved decks found for this printing.</p>
              ) : (
                <ul className="decklists">
                  {decklists.map((deck) => (
                    <li key={deck.url}>
                      <a href={deck.url} target="_blank" rel="noreferrer">
                        {deck.name || 'View decklist'}
                      </a>
                      {deck.player && ` by ${deck.player}`}
                      {' · '}{deck.copies} {deck.copies === 1 ? 'copy' : 'copies'}
                    </li>
                  ))}
                </ul>
              )}
            </section>
          )}

          {prices.length > 0 && (
            <section className="price-section">
              <h3>Price Information</h3>
              <div className="price-grid">
                {prices.map(([key, label]) => (
                  <div key={key} className="price-item">
                    <span className="price-label">{label}</span>
                    <span className="price-value">${priceData.prices_usd[key].toFixed(2)}</span>
                  </div>
                ))}
              </div>
              <a className="price-source" href={priceData.url} target="_blank" rel="noreferrer">
                PriceCharting ↗
              </a>
            </section>
          )}

        </div>
      </div>
    </div>
  )
}

function App() {
  const [search, setSearch] = useState('')
  const [filters, setFilters] = useState({ has_price: false, has_decks: false })
  const [cards, setCards] = useState([])
  const [hasMore, setHasMore] = useState(false)
  const [loading, setLoading] = useState(false)
  const [loadingMore, setLoadingMore] = useState(false)
  const [error, setError] = useState('')
  const [searched, setSearched] = useState(false)
  const [lastQuery, setLastQuery] = useState('')
  const [selected, setSelected] = useState(null)
  const currentSearch = useRef(null)

  useEffect(() => () => currentSearch.current?.abort(), [])

  async function runSearch(text, activeFilters = filters, append = false) {
    currentSearch.current?.abort()
    const query = text.trim()
    setError('')
    if (!query && !activeFilters.has_price && !activeFilters.has_decks) {
      setCards([])
      setLastQuery('')
      setSearched(false)
      setHasMore(false)
      setLoading(false)
      setLoadingMore(false)
      return
    }

    const controller = new AbortController()
    currentSearch.current = controller
    setLoading(!append)
    setLoadingMore(append)
    if (!append) {
      setSearched(true)
      setLastQuery(query)
      setHasMore(false)
    }

    try {
      const offset = append ? cards.length : 0
      const params = new URLSearchParams({ q: query, limit: PAGE_SIZE + 1, offset })
      if (activeFilters.has_price) params.set('has_price', 'true')
      if (activeFilters.has_decks) params.set('has_decks', 'true')
      const response = await fetch(
        `${API_URL}/api/cards?${params}`,
        { signal: controller.signal }
      )
      if (!response.ok) throw new Error(`Server returned ${response.status}`)
      const data = await response.json()
      if (controller.signal.aborted) return

      // The extra result tells us whether there is another page.
      const page = data.slice(0, PAGE_SIZE)
      setCards(append ? [...cards, ...page] : page)
      setHasMore(data.length > PAGE_SIZE)
    } catch (err) {
      if (controller.signal.aborted) return
      if (!append) setCards([])
      setError('Could not reach the card database. Is the backend running?')
      console.error(err)
    } finally {
      if (!controller.signal.aborted) {
        setLoading(false)
        setLoadingMore(false)
      }
    }
  }

  function handleSubmit(event) {
    event.preventDefault()
    runSearch(search)
  }

  function handleChip(name) {
    setSearch(name)
    runSearch(name)
  }

  function toggleFilter(key) {
    const next = { ...filters, [key]: !filters[key] }
    setFilters(next)
    runSearch(searched ? lastQuery : search, next)
  }

  const resultContext = lastQuery ? `for “${lastQuery}”` : 'with the selected filters'

  return (
    <div className={searched ? 'app searched' : 'app'}>
      <header className="brand">
        <h1 className="title">
          <a className="logo" href={import.meta.env.BASE_URL} aria-label="PokeIndex home" />
          PokeIndex
        </h1>
        <p className="tagline">Search every Pokémon trading card</p>
      </header>

      <form className="search" onSubmit={handleSubmit}>
        <svg className="search-icon" viewBox="0 0 24 24" aria-hidden="true">
          <circle cx="11" cy="11" r="7" />
          <path d="M20 20l-4-4" />
        </svg>
        <input
          type="text"
          placeholder="Search for a Pokémon card..."
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          aria-label="Search cards"
        />
        <button type="submit" disabled={loading}>
          {loading ? 'Searching…' : 'Search'}
        </button>
      </form>

      <div className="search-filters" role="group" aria-label="Search filters">
        <span className="chips-label">Filter by</span>
        <button
          type="button"
          className="chip price-filter"
          aria-label="PriceCharting prices"
          title="Cards with a saved PriceCharting price"
          aria-pressed={filters.has_price}
          onClick={() => toggleFilter('has_price')}
        >
          {filters.has_price && <span aria-hidden="true">✓ </span>}$
        </button>
        <button
          type="button"
          className="chip deck-filter"
          title="Cards used in a saved competitive decklist"
          aria-pressed={filters.has_decks}
          onClick={() => toggleFilter('has_decks')}
        >
          {filters.has_decks && <span aria-hidden="true">✓ </span>}Competitive decks
        </button>
      </div>

      {!searched && (
        <section className="evolution-section">
          <h2>Suggested Evolution Searches</h2>
          <div className="evolution-lines">
            {EVOLUTION_LINES.map((line) => (
              <div className="evolution-line" key={line.name}>
                <h3>{line.name}</h3>
                <div className="evolution-pokemon">
                  {line.pokemon.map((pokemon, index) => (
                    <span className="evolution-step" key={pokemon}>
                      <button
                        type="button"
                        className="evolution-chip"
                        onClick={() => handleChip(pokemon)}
                      >
                        {pokemon}
                      </button>
                      {index < line.pokemon.length - 1 && (
                        <span className="evolution-arrow">→</span>
                      )}
                    </span>
                  ))}
                </div>
              </div>
            ))}
          </div>
        </section>
      )}

      {!searched && (
        <div className="chips">
          <span className="chips-label">Try</span>
          {SUGGESTIONS.map((name) => (
            <button
              key={name}
              type="button"
              className="chip"
              onClick={() => handleChip(name)}
            >
              {name}
            </button>
          ))}
        </div>
      )}

      {error && <p className="message error">{error}</p>}

      {!error && searched && !loading && cards.length === 0 && (
        <p className="message">No cards found {resultContext}.</p>
      )}

      {!error && searched && !loading && cards.length > 0 && (
        <p className="results-meta">
          {cards.length}
          {hasMore ? '+' : ''} {cards.length === 1 ? 'result' : 'results'} {resultContext}
        </p>
      )}

      {loading ? (
        <ul className="grid">
          {Array.from({ length: 8 }).map((_, i) => (
            <li key={i} className="card">
              <div className="art skeleton" />
              <div className="skeleton line" />
              <div className="skeleton line short" />
            </li>
          ))}
        </ul>
      ) : (
        <ul className="grid">
          {cards.map((card) => (
            <li
              key={card.id}
              className={isHolo(card.rarity) ? 'card holo' : 'card'}
            >
              <button
                type="button"
                className="card-button"
                onClick={() => setSelected(card)}
              >
                <div className="art">
                  {card.image_url ? (
                    <img
                      src={card.image_url}
                      alt={`${card.name} (${card.set} #${card.card_number})`}
                      loading="lazy"
                      referrerPolicy="no-referrer"
                    />
                  ) : (
                    <span className="no-image">No image</span>
                  )}
                </div>
                <div className="card-title-row">
                  <h2>{card.name}</h2>
                  {(card.has_price || card.deck_count > 0) && (
                    <span className="card-tags">
                      {card.has_price && (
                        <span className="card-tag price-tag" role="img"
                          aria-label="PriceCharting data available" title="PriceCharting data available">
                          $
                        </span>
                      )}
                      {card.deck_count > 0 && (
                        <span className="card-tag deck-tag" title="Saved competitive decklists using this printing">
                          <svg aria-hidden="true" viewBox="0 0 16 16">
                            <rect x="5.5" y="3" width="7.3" height="10" rx="1.4" />
                            <path d="M3.5 5H3v6.5c0 1.5 1 2.7 2.8 3" />
                          </svg>
                          {card.deck_count} {card.deck_count === 1 ? 'deck' : 'decks'}
                        </span>
                      )}
                    </span>
                  )}
                </div>
                <p>
                  {card.set} · #{card.card_number}
                </p>
                {card.rarity && (
                  <span className={isHolo(card.rarity) ? 'badge rare' : 'badge'}>
                    {card.rarity}
                  </span>
                )}
              </button>
            </li>
          ))}
        </ul>
      )}

      {!loading && hasMore && (
        <button
          type="button"
          className="more"
          disabled={loadingMore}
          onClick={() => runSearch(lastQuery, filters, true)}
        >
          {loadingMore ? 'Loading…' : 'Load more'}
        </button>
      )}

      {selected && (
        <CardModal
          key={selected.id}
          card={selected}
          onClose={() => setSelected(null)}
          onSelect={setSelected}
        />
      )}
    </div>
  )
}

export default App
