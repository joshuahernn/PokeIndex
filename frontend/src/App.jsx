import { useEffect, useState } from 'react'
import './App.css'

const API_URL = import.meta.env.VITE_API_URL || 'http://127.0.0.1:8000'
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
const EMPTY_FILTERS = {
  supertype: '', type: '', stage: '', subtype: '',
  rarity: '', weakness: '', set: '',
}

function isHolo(rarity) {
  return HOLO_RARITIES.includes(rarity)
}

function buildParams(query, filters, offset) {
  const params = new URLSearchParams({ q: query, limit: PAGE_SIZE, offset })
  Object.entries(filters).forEach(([key, value]) => {
    if (value) params.set(key, value)
  })
  return params.toString()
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

function CardModal({ card, onClose, onPick, onSearch }) {  
  const [details, setDetails] = useState(null)
  const [failed, setFailed] = useState(false)

  useEffect(() => {
    const controller = new AbortController()
    setDetails(null)
    setFailed(false)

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

  const info = details || {}
  const isTrainer = info.supertype === 'Trainer'

  const evolutionLine = EVOLUTION_LINES.find((line) =>
  line.pokemon.includes(card.name)
  )

  // [label, shown value, filter key, filter value]
  const stats = [
    ['Set', info.set_name ? `${info.set_name} (${info.set_code})` : card.set, 'set', info.set_name],
    ['Number', info.card_number || card.card_number],
    ['Rarity', info.rarity || card.rarity, 'rarity', info.rarity || card.rarity],
    ['Stage', info.stage, 'stage', info.stage],
    ['Type', info.subtype, 'subtype', info.subtype],
    ['Weakness', info.weakness, 'weakness', info.weakness],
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

        <div className={isHolo(card.rarity) ? 'modal-art holo' : 'modal-art'}>
          <div className="art">
            {card.image_url ? (
              <img
                src={card.image_url}
                alt={`${card.name} (${card.set} #${card.card_number})`}
                referrerPolicy="no-referrer"
              />
            ) : (
              <span className="no-image">No image</span>
            )}
          </div>
        </div>

        <div className="modal-info">
          <h2>{card.name}</h2>

          {evolutionLine && (
            <section className="evolution-section">
              <h3>{evolutionLine.name}</h3>
              <div className="evolution-pokemon">
                {evolutionLine.pokemon.map((pokemon, index) => (
                  <span className="evolution-step" key={pokemon}>
                    <button
                      type="button"
                      className="attr"
                      onClick={() => onSearch(pokemon)}
                    >
                      {pokemon}
                    </button>
                    {index < evolutionLine.pokemon.length - 1 && (
                      <span className="evolution-arrow">→</span>
                    )}
                  </span>
                ))}
              </div>
            </section>
          )}

          <section className="price-section">
            <h3>Price Information</h3>

            <div className="price-grid">
              <div className="price-item">
                <span className="price-label">Market Price</span>
                <span className="price-value">$25.50</span>
              </div>

              <div className="price-item">
                <span className="price-label">Low Price</span>
                <span className="price-value">$21.00</span>
              </div>

              <div className="price-item">
                <span className="price-label">High Price</span>
                <span className="price-value">$30.00</span>
              </div>
            </div>

            <p className="price-source">Source: PriceCharting</p>
            
          </section>
          <h2>{card.name}</h2>
            {evolutionLine && (
              <section className="evolution-section">
                <h3>{evolutionLine.name}</h3>
                <div className="evolution-pokemon">
                  {evolutionLine.pokemon.map((pokemon, index) => (
                    <span className="evolution-step" key={pokemon}>
                      <button
                        type="button"
                        className="attr"
                        onClick={() => onSearch(pokemon)}
                      >
                        {pokemon}
                      </button>
                      {index < evolutionLine.pokemon.length - 1 && (
                        <span className="evolution-arrow">→</span>
                      )}
                    </span>
                  ))}
                </div>
              </section>
            )}

          {details && (
            <div className="subtitle">
              {info.supertype && (
                <button
                  type="button"
                  className="attr"
                  onClick={() => onPick('supertype', info.supertype)}
                >
                  {info.supertype}
                </button>
              )}
              {info.hp ? <span className="hp">{info.hp} HP</span> : null}
              {(info.types || []).map((t) => (
                <button
                  type="button"
                  className="attr"
                  key={t}
                  onClick={() => onPick('type', t)}
                >
                  {t}
                </button>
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

          {details && isTrainer && trainerText(info) && (
            <section>
              <h3>Card text</h3>
              <p className="attack-text">{trainerText(info)}</p>
            </section>
          )}

          {details && (
            <dl className="stats">
              {stats.map(([label, value, key, filterValue]) => (
                <div key={label}>
                  <dt>{label}</dt>
                  <dd>
                    {key && filterValue ? (
                      <button
                        type="button"
                        className="attr"
                        onClick={() => onPick(key, filterValue)}
                        title={`Show all cards with this ${label.toLowerCase()}`}
                      >
                        {value}
                      </button>
                    ) : (
                      value
                    )}
                  </dd>
                </div>
              ))}
            </dl>
          )}

          {info.source_url && (
            <a
              className="source"
              href={info.source_url}
              target="_blank"
              rel="noreferrer"
            >
              View source page ↗
            </a>
          )}
        </div>
      </div>
    </div>
  )
}

function App() {
  const [search, setSearch] = useState('')
  const [filters, setFilters] = useState(EMPTY_FILTERS)
  const [options, setOptions] = useState(null)
  const [cards, setCards] = useState([])
  const [hasMore, setHasMore] = useState(false)
  const [loading, setLoading] = useState(false)
  const [loadingMore, setLoadingMore] = useState(false)
  const [error, setError] = useState('')
  const [searched, setSearched] = useState(false)
  const [lastQuery, setLastQuery] = useState('')
  const [selected, setSelected] = useState(null)
  const [showAdvanced, setShowAdvanced] = useState(false)

  const activeFilters = Object.entries(filters).filter(([, value]) => value)

  // Load the clickable filter values once
  useEffect(() => {
    fetch(`${API_URL}/api/cards/filters`)
      .then((response) => (response.ok ? response.json() : null))
      .then(setOptions)
      .catch(() => setOptions(null))
  }, [])

  async function runSearch(text, activeSet, append = false, openFirst = false) {
    const query = text.trim()
    const hasFilter = Object.values(activeSet).some(Boolean)
    if (!query && !hasFilter) return

    if (append) {
      setLoadingMore(true)
    } else {
      setLoading(true)
      setSearched(true)
      setLastQuery(query)
    }
    setError('')

    try {
      const offset = append ? cards.length : 0
      const response = await fetch(
        `${API_URL}/api/cards?${buildParams(query, activeSet, offset)}`
      )
      if (!response.ok) throw new Error(`Server returned ${response.status}`)
      const data = await response.json()

      setCards(append ? [...cards, ...data] : data)
      setHasMore(data.length === PAGE_SIZE)

      if (openFirst) {
        setSelected(data.length > 0 ? data[0] : null)
      }
    } catch (err) {
      if (!append) setCards([])
      setHasMore(false)
      setError('Could not reach the card database. Is the backend running?')
      console.error(err)
    } finally {
      setLoading(false)
      setLoadingMore(false)
    }
  }

  function handleSubmit(event) {
    event.preventDefault()
    runSearch(search, filters)
  }

  function handleChip(name) {
    setSearch(name)
    runSearch(name, filters)
  }

  function handleEvolutionClick(pokemon) {
  setSelected(null)
  setSearch(pokemon)
  runSearch(pokemon, filters, false, true)
  }

  // Click a filter value to apply it; click it again to remove it
  function pickFilter(key, value) {
    const next = { ...filters, [key]: filters[key] === value ? '' : value }
    setFilters(next)
    runSearch(search, next)
  }

  function clearFilters() {
    setFilters(EMPTY_FILTERS)
    if (search.trim()) {
      runSearch(search, EMPTY_FILTERS)
    } else {
      setCards([])
      setSearched(false)
      setHasMore(false)
    }
  }

  // Used by the card viewer: apply the filter and close it
  function pickFromModal(key, value) {
    setSelected(null)
    const next = { ...filters, [key]: value }
    setFilters(next)
    runSearch(search, next)
  }

  const summary = [lastQuery && `“${lastQuery}”`, ...activeFilters.map(([, v]) => v)]
    .filter(Boolean)
    .join(' · ')

  return (
    <div className={searched ? 'app searched' : 'app'}>
      <header className="brand">
        <h1 className="title">
          <span className="logo" aria-hidden="true" />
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

      {!searched && (
        <section className="evolution-section">
          <h2>Explore Evolution Lines</h2>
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

      {options && (
  <div className="advanced">
    <button
      type="button"
      className={showAdvanced ? 'advanced-toggle open' : 'advanced-toggle'}
      aria-expanded={showAdvanced}
      aria-controls="advanced-panel"
      onClick={() => setShowAdvanced((open) => !open)}
    >
      <svg viewBox="0 0 24 24" aria-hidden="true" className="sliders">
        <path d="M4 7h10M18 7h2M4 17h2M10 17h10" />
        <circle cx="16" cy="7" r="2" />
        <circle cx="8" cy="17" r="2" />
      </svg>
      <span>Advanced search</span>
      {activeFilters.length > 0 && (
        <span className="count-badge">{activeFilters.length}</span>
      )}
      <svg viewBox="0 0 24 24" aria-hidden="true" className="chevron">
        <path d="M6 9l6 6 6-6" />
      </svg>
    </button>

    {showAdvanced && (
      <section className="filters" id="advanced-panel" aria-label="Filters">
        {FILTER_GROUPS.map(([key, label]) =>
          (options[key] || []).length > 0 ? (
            <div className="filter-row" key={key}>
              <span className="filter-label">{label}</span>
              <div className="filter-values">
                {options[key].map(({ value, count }) => (
                  <button
                    key={value}
                    type="button"
                    className={filters[key] === value ? 'chip active' : 'chip'}
                    aria-pressed={filters[key] === value}
                    onClick={() => pickFilter(key, value)}
                    title={`${count} cards`}
                  >
                    {value}
                  </button>
                ))}
              </div>
            </div>
          ) : null
        )}

        {(options.set || []).length > 0 && (
          <div className="filter-row">
            <span className="filter-label">Set</span>
            <select
              className="select"
              value={filters.set}
              onChange={(e) => {
                const next = { ...filters, set: e.target.value }
                setFilters(next)
                runSearch(search, next)
              }}
            >
              <option value="">All sets</option>
              {options.set.map(({ value, count }) => (
                <option key={value} value={value}>
                  {value} ({count})
                </option>
              ))}
            </select>
          </div>
        )}

        {activeFilters.length > 0 && (
          <button type="button" className="clear" onClick={clearFilters}>
            Clear filters ({activeFilters.length})
          </button>
        )}
      </section>
    )}
  </div>
)}

      {error && <p className="message error">{error}</p>}

      {!error && searched && !loading && cards.length === 0 && (
        <p className="message">No cards found for {summary || 'that search'}.</p>
      )}

      {!error && searched && !loading && cards.length > 0 && (
        <p className="results-meta">
          {cards.length}
          {hasMore ? '+' : ''} {cards.length === 1 ? 'result' : 'results'} for{' '}
          {summary}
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
                <h2>{card.name}</h2>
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
          onClick={() => runSearch(search, filters, true)}
        >
          {loadingMore ? 'Loading…' : 'Load more'}
        </button>
      )}

      {selected && (
        <CardModal
          card={selected}
          onClose={() => setSelected(null)}
          onPick={pickFromModal}
          onSearch={handleEvolutionClick}

        />
      )}
    </div>
  )
}

export default App