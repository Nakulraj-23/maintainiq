import { useState, type FormEvent, type ReactNode } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { Search, X } from "lucide-react";
import { ApiError } from "../api/client";
import { api } from "../api/endpoints";
import type { LibraryNote, SearchHit } from "../api/types";
import { Button } from "../components/Button";
import { Chip } from "../components/Chip";
import { PageHeader } from "../components/PageHeader";
import { Panel } from "../components/Panel";
import { EmptyState, ErrorState, SkeletonBlock } from "../components/States";
import { useResource } from "../hooks/useResource";
import { plural, slugTitle } from "../lib/format";

const STOP = new Set(["while", "the", "and", "with", "that", "from", "this", "are", "was", "for"]);
function mark(text: string, q: string): ReactNode[] {
  const words = new Set(q.toLowerCase().match(/[a-z]{3,}/g)?.filter((w) => !STOP.has(w)).map((w) => w.replace(/(ing|ed|es|s)$/, "")) ?? []);
  return text.split(/([A-Za-z]+)/).map((p, i) => (i % 2 === 1 && words.has(p.toLowerCase().replace(/(ing|ed|es|s)$/, "")) ? <mark key={i}>{p}</mark> : p));
}

export default function Library() {
  const { slug } = useParams();
  const navigate = useNavigate();
  const res = useResource(() => api.library(), []);
  const [q, setQ] = useState("");
  const [query, setQuery] = useState<string | null>(null);
  const [hits, setHits] = useState<SearchHit[] | null>(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);

  const notes = res.data ?? [];
  const selected = notes.find((n) => n.slug === slug) ?? notes[0];

  async function submit(e: FormEvent) {
    e.preventDefault();
    const term = q.trim();
    if (term.length < 2) { setErr("Type at least two characters."); return; }
    setBusy(true); setErr(null);
    try { const r = await api.search(term, 6); setHits(r.hits); setQuery(term); }
    catch (ex) { setErr(ex instanceof ApiError ? ex.message : "Search failed. Try again."); }
    finally { setBusy(false); }
  }
  const clear = () => { setQ(""); setQuery(null); setHits(null); setErr(null); };

  return (
    <>
      <PageHeader title="Library of known faults" subtitle={`${plural(notes.length || 11, "fault note")} (failure modes), each split into short passages the AI can quote as proof.`} />
      <form className="searchbar" role="search" onSubmit={(e) => void submit(e)}>
        <div className="input-wrap">
          <Search size={16} strokeWidth={1.75} className="input-icon" aria-hidden="true" />
          <input className="input input-search" type="search" aria-label="Search the library" placeholder="Describe a symptom, for example: pressure falls while compressor stopped"
            value={q} onChange={(e) => setQ(e.target.value)} />
        </div>
        <Button type="submit" variant="primary" loading={busy}>Search</Button>
        {query !== null && <Button onClick={clear} icon={<X size={16} strokeWidth={1.75} aria-hidden="true" />}>Clear</Button>}
      </form>
      {err && <p className="inline-error" role="alert">{err}</p>}

      {res.error && !res.data ? <ErrorState error={res.error} onRetry={res.reload} />
        : res.loading ? <div className="master-detail"><SkeletonBlock height={460} /><SkeletonBlock height={460} /></div>
        : (
          <div className="master-detail" data-mode={slug || query !== null ? "detail" : "list"}>
            <aside className="master" aria-label="Fault notes">
              <ul className="note-list">
                {notes.map((n) => (
                  <li key={n.slug}>
                    <Link to={`/library/${n.slug}`} onClick={() => { setQuery(null); setHits(null); }} className={`note-item ${query === null && selected?.slug === n.slug ? "is-selected" : ""}`}
                      aria-current={query === null && selected?.slug === n.slug ? "true" : undefined}>
                      <span className="note-title">{n.title}</span>
                      <span className="note-meta">{plural(n.sections.length, "passage")} · {plural(n.parts.length, "usual part")}</span>
                    </Link>
                  </li>
                ))}
              </ul>
            </aside>
            <div className="detail">
              <button className="back-link detail-back" onClick={() => { clear(); navigate("/library"); }}>All notes</button>
              {query !== null && hits ? <Results query={query} hits={hits} /> : selected ? <NoteView note={selected} /> : null}
            </div>
          </div>
        )}
    </>
  );
}

function Results({ query, hits }: { query: string; hits: SearchHit[] }) {
  return (
    <Panel title={`Results for “${query}”`} subtitle="Two searches are combined: one matches by meaning, one by keywords. Passages found by both rise to the top. Rank 1 is the best match; a higher combined score is better." labelledBy="results-title">
      {hits.length === 0 ? <EmptyState title="No passages matched">Try describing the symptom in different words.</EmptyState> : (
        <ol className="hits">
          {hits.map((h, i) => (
            <li key={h.chunk_id} className="hit">
              <div className="hit-top">
                <span className="hit-pos">{i + 1}</span>
                <Link to={`/library/${h.doc_slug}`} className="hit-title">{slugTitle(h.doc_slug)} › {h.section}</Link>
              </div>
              <p className="hit-text">{mark(h.text, query)}</p>
              <dl className="ranks">
                <div><dt>Match by meaning (rank)</dt><dd>{h.vector_rank ? `#${h.vector_rank}` : "not in the top results"}</dd></div>
                <div><dt>Match by keywords (rank)</dt><dd>{h.keyword_rank ? `#${h.keyword_rank}` : "no keyword match"}</dd></div>
                <div><dt>Combined score</dt><dd>{h.score.toFixed(4)}</dd></div>
              </dl>
            </li>
          ))}
        </ol>
      )}
    </Panel>
  );
}

function NoteView({ note }: { note: LibraryNote }) {
  return (
    <div className="stack">
      <Panel>
        <h2 className="wo-title">{note.title}</h2>
        <dl className="facts">
          <div><dt>Usual parts</dt><dd>{note.parts.length ? <span className="chips">{note.parts.map((p) => <Chip key={p}>{p}</Chip>)}</span> : "None"}</dd></div>
          <div><dt>Typical repair time</dt><dd>{note.labour_hours} hours</dd></div>
          <div><dt>Sources</dt><dd>{note.sources_todo ? <Chip tone="watch">Sources to be added</Chip> : note.sources}</dd></div>
        </dl>
      </Panel>
      {note.sections.map((s) => (
        <Panel key={s.heading} title={s.heading} labelledBy={`sec-${s.chunk_id}`}>
          <p className="prose">{s.text}</p>
          {s.chunk_id !== null && <p className="muted passage-id">Passage {s.chunk_id}</p>}
        </Panel>
      ))}
    </div>
  );
}
