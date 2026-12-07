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
// Filter groups shown as chips. "set" is shown as a dropdown instead.
const FILTER_GROUPS = [
  ['supertype', 'Category'],
  ['type', 'Energy type'],
  ['stage', 'Stage'],
  ['subtype', 'Trainer type'],
  ['rarity', 'Rarity'],
  ['weakness', 'Weakness'],
]
const EMPTY_ADVANCED_FILTERS = {
  supertype: '', type: '', stage: '', subtype: '',
  rarity: '', weakness: '', set: '',
}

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

function CardModal({ card, onClose, onSelect, options, onFilter }) {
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

  function filterAttribute(key, value, label = value) {
    const option = options?.[key]?.find((item) => item.value === value)
    if (!option) return label
    return (
      <button type="button" className="attr" onClick={() => onFilter(key, value)}>
        {label}
      </button>
    )
  }

  const stats = [
    ['Set', setName && info.set_code ? `${setName} (${info.set_code})` : setName, 'set', setName],
    ['Number', info.card_number || card.card_number],
    ['Rarity', info.rarity || card.rarity, 'rarity'],
    ['Stage', info.stage, 'stage'],
    ['Type', info.subtype, 'subtype'],
    ['Weakness', info.weakness, 'weakness'],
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
              {info.supertype && <span>{filterAttribute('supertype', info.supertype)}</span>}
              {info.hp ? <span className="hp">{info.hp} HP</span> : null}
              {(info.types || []).map((type) => (
                <span key={type}>{filterAttribute('type', type)}</span>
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
              {stats.map(([label, value, key, filterValue = value]) => (
                <div key={label}>
                  <dt>{label}</dt>
                  <dd>{key ? filterAttribute(key, filterValue, value) : value}</dd>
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
  const [filters, setFilters] = useState({ ...EMPTY_ADVANCED_FILTERS, has_price: false, has_decks: false })
  const [showAdvanced, setShowAdvanced] = useState(false)
  const [options, setOptions] = useState(null)
  const [optionsFailed, setOptionsFailed] = useState(false)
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

  // The panel and the card's clickable attributes use the same filter values.
  const needsOptions = showAdvanced || Boolean(selected)
  useEffect(() => {
    if (!needsOptions || options) return
    const controller = new AbortController()
    fetch(`${API_URL}/api/cards/filters`, { signal: controller.signal })
      .then((response) => {
        if (!response.ok) throw new Error(response.status)
        return response.json()
      })
      .then(setOptions)
      .catch(() => {
        if (!controller.signal.aborted) setOptionsFailed(true)
      })
    return () => controller.abort()
  }, [needsOptions, options])

  async function runSearch(text, activeFilters = filters, append = false) {
    currentSearch.current?.abort()
    const query = text.trim()
    setError('')
    if (!query && !Object.values(activeFilters).some(Boolean)) {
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
      for (const [key, value] of Object.entries(activeFilters)) {
        if (value) params.set(key, value)
      }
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

  function applyFilters(next) {
    setFilters(next)
    runSearch(searched ? lastQuery : search, next)
  }

  function setFilter(key, value) {
    applyFilters({ ...filters, [key]: value })
  }

  function pickFromModal(key, value) {
    setSelected(null)
    setShowAdvanced(true)
    setFilter(key, value)
  }

  const advancedCount = Object.keys(EMPTY_ADVANCED_FILTERS).filter((key) => filters[key]).length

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
        <button type="submit">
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
          onClick={() => setFilter('has_price', !filters.has_price)}
        >
          {filters.has_price && <span aria-hidden="true">✓ </span>}$
        </button>
        <button
          type="button"
          className="chip deck-filter"
          title="Cards used in a saved competitive decklist"
          aria-pressed={filters.has_decks}
          onClick={() => setFilter('has_decks', !filters.has_decks)}
        >
          {filters.has_decks && <span aria-hidden="true">✓ </span>}Competitive decks
        </button>
      </div>

      <div className="advanced">
        <button
          type="button"
          className={showAdvanced ? 'advanced-toggle open' : 'advanced-toggle'}
          aria-expanded={showAdvanced}
          aria-controls="advanced-panel"
          onClick={() => {
            setOptionsFailed(false)
            setShowAdvanced(!showAdvanced)
          }}
        >
          <svg viewBox="0 0 24 24" aria-hidden="true">
            <path d="M4 7h10M18 7h2M4 17h2M10 17h10" />
            <circle cx="16" cy="7" r="2" />
            <circle cx="8" cy="17" r="2" />
          </svg>
          <span>Advanced search</span>
          {advancedCount > 0 && <span className="count-badge">{advancedCount}</span>}
          <svg viewBox="0 0 24 24" aria-hidden="true" className="chevron">
            <path d="M6 9l6 6 6-6" />
          </svg>
        </button>
        {showAdvanced && (
          <section className="filters" id="advanced-panel" aria-label="Advanced search filters">
            {!options && (
              <p role="status">{optionsFailed ? 'Could not load filters. Reopen to retry.' : 'Loading filters…'}</p>
            )}
            {FILTER_GROUPS.map(([key, label]) => options?.[key]?.length > 0 && (
              <div className="filter-row" key={key} role="group" aria-label={label}>
                <span className="filter-label">{label}</span>
                <div className="filter-values">
                  {options[key].map(({ value, count }) => (
                    <button
                      key={value}
                      type="button"
                      className={filters[key] === value ? 'chip active' : 'chip'}
                      aria-pressed={filters[key] === value}
                      onClick={() => setFilter(key, filters[key] === value ? '' : value)}
                      title={`${count} cards`}
                    >
                      {value}
                    </button>
                  ))}
                </div>
              </div>
            ))}
            {options?.set?.length > 0 && (
              <div className="filter-row">
                <label className="filter-label" htmlFor="set-filter">Set</label>
                <select
                  id="set-filter"
                  className="select"
                  value={filters.set}
                  onChange={(event) => setFilter('set', event.target.value)}
                >
                  <option value="">All sets</option>
                  {options.set.map(({ value, count }) => (
                    <option key={value} value={value}>{value} ({count})</option>
                  ))}
                </select>
              </div>
            )}
            {advancedCount > 0 && (
              <button
                type="button"
                className="clear"
                onClick={() => applyFilters({ ...filters, ...EMPTY_ADVANCED_FILTERS })}
              >
                Clear advanced filters ({advancedCount})
              </button>
            )}
          </section>
        )}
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
          options={options}
          onFilter={pickFromModal}
        />
      )}
    </div>
  )
}

export default App
