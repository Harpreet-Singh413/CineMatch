import { useState } from "react";

const EXAMPLES = [
  "Movies like Inception",
  "Series like Money Heist",
  "Feel-good Hindi comedies",
  "Dark thrillers like Se7en",
];

function Providers({ label, list }) {
  if (!list.length) return null;
  return (
    <div className="prov">
      <span className="prov-label">{label}</span>
      <ul>
        {list.map((p) => (
          <li key={p.name} title={p.name}>
            {p.logo ? <img src={p.logo} alt={p.name} /> : null}
            <span>{p.name}</span>
          </li>
        ))}
      </ul>
    </div>
  );
}

function Card({ item }) {
  const nowhere = !item.stream.length && !item.rent.length && !item.buy.length;
  return (
    <article className="card">
      {item.poster ? (
        <img className="poster" src={item.poster} alt={`${item.title} poster`} loading="lazy" />
      ) : (
        <div className="poster empty">No poster</div>
      )}
      <div className="body">
        <h3>
          {item.title} <small>{item.year}</small>
        </h3>
        <p className="meta">
          {item.type === "tv" ? "Series" : "Movie"}
          {item.rating ? ` · ${item.rating}/10` : ""}
        </p>
        <p className="reason">{item.reason}</p>
        <Providers label="Stream on" list={item.stream} />
        <Providers label="Rent" list={item.rent} />
        <Providers label="Buy" list={item.buy} />
        {nowhere && <p className="none">Not available on any service in your region right now.</p>}
      </div>
    </article>
  );
}

export default function App() {
  const [query, setQuery] = useState("");
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  async function search(q) {
    const text = (q ?? query).trim();
    if (text.length < 2) return;
    setQuery(text);
    setLoading(true);
    setError("");
    try {
      const res = await fetch("/api/recommend", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ query: text, region: "IN" }),
      });
      const json = await res.json();
      if (!res.ok) throw new Error(json.detail || "Something went wrong.");
      setData(json);
    } catch (e) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  }

  return (
    <main>
      <header>
        <h1>What should you watch next?</h1>
        <p>Name something you loved. We'll find similar titles and show where to stream them in India.</p>
        <div className="search">
          <input
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && search()}
            placeholder="e.g. movies like Inception"
            aria-label="Describe what you want to watch"
          />
          <button onClick={() => search()} disabled={loading}>
            {loading ? "Finding..." : "Find titles"}
          </button>
        </div>
        <div className="chips">
          {EXAMPLES.map((e) => (
            <button key={e} className="chip" onClick={() => search(e)}>
              {e}
            </button>
          ))}
        </div>
      </header>

      {error && <p className="error" role="alert">{error} Check your search and try again.</p>}
      {loading && <p className="status">Picking titles and checking where they stream...</p>}

      {data && !loading && (
        <section className="results">
          {data.results.map((r) => (
            <Card key={`${r.type}-${r.title}-${r.year}`} item={r} />
          ))}
          <p className="credit">Streaming data by JustWatch, via TMDB. Availability can change.</p>
        </section>
      )}
    </main>
  );
}
