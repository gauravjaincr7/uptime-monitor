import { useCallback, useEffect, useState } from "react";
import { addUrl, fetchUrls, removeUrl } from "./api";

function formatTime(isoString) {
  if (!isoString) return "—";
  return new Date(isoString).toLocaleString();
}

function StatusBadge({ isUp }) {
  if (isUp === null || isUp === undefined) {
    return <span className="badge pending">Pending</span>;
  }
  return (
    <span className={`badge ${isUp ? "up" : "down"}`}>
      {isUp ? "Up" : "Down"}
    </span>
  );
}

export default function App() {
  const [urls, setUrls] = useState([]);
  const [newUrl, setNewUrl] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const loadUrls = useCallback(async () => {
    try {
      const data = await fetchUrls();
      setUrls(data);
      setError("");
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadUrls();
    const interval = setInterval(loadUrls, 5000);
    return () => clearInterval(interval);
  }, [loadUrls]);

  async function handleSubmit(event) {
    event.preventDefault();
    if (!newUrl.trim()) return;

    setSubmitting(true);
    setError("");
    try {
      await addUrl(newUrl.trim());
      setNewUrl("");
      await loadUrls();
    } catch (err) {
      setError(err.message);
    } finally {
      setSubmitting(false);
    }
  }

  async function handleDelete(id) {
    setError("");
    try {
      await removeUrl(id);
      await loadUrls();
    } catch (err) {
      setError(err.message);
    }
  }

  return (
    <div className="app">
      <header>
        <h1>Uptime Monitor</h1>
        <p className="subtitle">
          Health checks run every 60 seconds. Dashboard refreshes every 5 seconds.
        </p>
      </header>

      <section className="card add-form">
        <h2>Add URL</h2>
        <form onSubmit={handleSubmit}>
          <input
            type="url"
            placeholder="https://example.com"
            value={newUrl}
            onChange={(e) => setNewUrl(e.target.value)}
            required
          />
          <button type="submit" disabled={submitting}>
            {submitting ? "Adding…" : "Monitor URL"}
          </button>
        </form>
        {error && <p className="error">{error}</p>}
      </section>

      <section className="card">
        <div className="table-header">
          <h2>Monitored URLs</h2>
          <span className="count">{urls.length} total</span>
        </div>

        {loading ? (
          <p className="muted">Loading…</p>
        ) : urls.length === 0 ? (
          <p className="muted">
            No URLs yet. Add <code>https://example.com</code> and an invalid URL to
            test up/down detection.
          </p>
        ) : (
          <table>
            <thead>
              <tr>
                <th>URL</th>
                <th>Status</th>
                <th>HTTP Code</th>
                <th>Response Time</th>
                <th>Last Checked</th>
                <th></th>
              </tr>
            </thead>
            <tbody>
              {urls.map((item) => {
                const check = item.latest_check;
                return (
                  <tr key={item.id}>
                    <td className="url-cell">{item.url}</td>
                    <td>
                      <StatusBadge isUp={check?.is_up} />
                    </td>
                    <td>{check?.status_code ?? "—"}</td>
                    <td>
                      {check?.response_time_ms != null
                        ? `${check.response_time_ms} ms`
                        : "—"}
                    </td>
                    <td>{formatTime(check?.checked_at)}</td>
                    <td>
                      <button
                        className="danger"
                        onClick={() => handleDelete(item.id)}
                      >
                        Remove
                      </button>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        )}
      </section>
    </div>
  );
}
