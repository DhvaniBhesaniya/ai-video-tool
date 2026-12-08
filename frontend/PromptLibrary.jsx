import React, {useEffect, useState} from 'react';
import {api} from './api.js';

const styles = {whiteboard: 'Whiteboard', stickman: 'Stickman', motion_graphics: 'Motion Graphics', kinetic_typography: 'Kinetic Typography'};

function ReferenceText({slug, close}) {
  const [reference, setReference] = useState(null);
  const [error, setError] = useState('');
  useEffect(() => {
    let current = true;
    api(`/api/prompts/references/${encodeURIComponent(slug)}`).then((item) => {if (current) setReference(item);})
      .catch((failure) => {if (current) setError(failure.message);});
    return () => {current = false;};
  }, [slug]);
  return <section className="prompt-text" aria-label="Source prompt text">
    <div className="panel-title"><h3>{reference?.title ?? (reference ? `Reference by @${reference.author}` : 'Source prompt')}</h3>
      <button className="secondary" type="button" onClick={close}>Close prompt</button>
    </div>
    {error && <p role="alert" className="notice">{error}</p>}
    {reference ? <>
      <p className="muted">{reference.partial ? 'Partial prompt or creator’s description' : 'Full prompt'}</p>
      <pre tabIndex={0}>{reference.prompt}</pre>
    </> : !error && <p role="status" className="muted">Loading prompt…</p>}
  </section>;
}

function SourcePrompts() {
  const [category, setCategory] = useState('');
  const [query, setQuery] = useState('');
  const [offset, setOffset] = useState(0);
  const [catalogue, setCatalogue] = useState(null);
  const [categories, setCategories] = useState({});
  const [opened, setOpened] = useState(null);
  const [error, setError] = useState('');

  useEffect(() => {
    let current = true;
    setCatalogue(null);
    setError('');
    const params = new URLSearchParams({q: query, offset});
    if (category) params.set('category', category);
    const timer = setTimeout(() => {
      api(`/api/prompts/references?${params}`).then((result) => {
        if (current) {setCatalogue(result); setCategories(result.categories);}
      }).catch((failure) => {if (current) setError(failure.message);});
    }, query ? 250 : 0);
    return () => {current = false; clearTimeout(timer);};
  }, [category, query, offset]);

  function goTo(page) {
    setOpened(null);
    setOffset(page);
  }

  return <>
    <div className="settings prompt-filters">
      <label>Source category <select value={category} onChange={(event) => {
        setCategory(event.target.value); setOffset(0); setOpened(null);
      }}>
        <option value="">All categories</option>
        {Object.entries(categories).map(([id, label]) => <option key={id} value={id}>{label}</option>)}
      </select></label>
      <label>Search source prompts <input type="search" maxLength={100} value={query} placeholder="Topic or creator"
        onChange={(event) => {setQuery(event.target.value); setOffset(0); setOpened(null);}} /></label>
    </div>
    {error && <p role="alert" className="notice">{error}</p>}
    {!catalogue && !error && <p role="status" className="muted">Loading source prompts…</p>}
    {catalogue && !catalogue.available && <p className="muted">The project’s <code>prompt-library/videos.json</code> catalogue is missing or unreadable.</p>}
    {catalogue?.available && <>
      <p className="muted note" role="status">{catalogue.total ? `${offset + 1}–${offset + catalogue.items.length} of ${catalogue.total} source prompts` : 'No source prompts match.'}</p>
      {opened && <ReferenceText key={opened} slug={opened} close={() => setOpened(null)} />}
      <ul className="prompt-list">
        {catalogue.items.map((item) => <li key={item.slug}>
          <h3>{item.title ?? `Reference by @${item.author}`}</h3>
          <p className="muted">{item.title && `@${item.author} · `}{categories[item.category]} · {item.partial ? 'Partial or description' : 'Full prompt'}</p>
          {item.tags.length > 0 && <p className="muted">{item.tags.join(' · ')}</p>}
          <div className="actions">
            <button type="button" className="secondary" aria-label={`Read prompt ${item.title ?? `by @${item.author}`}`}
              aria-pressed={opened === item.slug} onClick={() => setOpened(item.slug)}>Read prompt</button>
          </div>
        </li>)}
      </ul>
      {(catalogue.previous_offset !== null || catalogue.next_offset !== null) && <div className="actions">
        <button type="button" className="secondary" disabled={catalogue.previous_offset === null}
          onClick={() => goTo(catalogue.previous_offset)}>Previous page</button>
        <button type="button" className="secondary" disabled={catalogue.next_offset === null}
          onClick={() => goTo(catalogue.next_offset)}>Next page</button>
      </div>}
    </>}
  </>;
}

export function PromptLibrary({selected, onApply, onClear}) {
  const [presets, setPresets] = useState(null);
  const [source, setSource] = useState(false);
  const [category, setCategory] = useState('');
  const [error, setError] = useState('');

  useEffect(() => {
    let current = true;
    api('/api/prompts/presets').then((items) => {if (current) setPresets(items);})
      .catch((failure) => {if (current) setError(failure.message);});
    return () => {current = false;};
  }, []);

  const active = presets?.find((preset) => preset.id === selected);
  return <section className="production-settings" aria-label="Prompt library">
    <details>
      <summary>Prompt library</summary>
      <div className="actions" aria-label="Prompt collections">
        <button type="button" className="secondary" aria-pressed={!source} onClick={() => setSource(false)}>Studio presets</button>
        <button type="button" className="secondary" aria-pressed={source} onClick={() => setSource(true)}>Source prompts</button>
      </div>
      {source ? <SourcePrompts /> : <>
        {error && <p role="alert" className="notice">{error}</p>}
        {!presets && !error && <p role="status" className="muted">Loading presets…</p>}
        {presets && <>
          <label className="prompt-category">Preset category <select value={category} onChange={(event) => setCategory(event.target.value)}>
            <option value="">All categories</option>
            {[...new Set(presets.map((preset) => preset.category))].map((name) => <option key={name}>{name}</option>)}
          </select></label>
          <ul className="prompt-list">
            {presets.filter((preset) => !category || category === preset.category).map((preset) => <li key={preset.id}>
              <h3>{preset.title}</h3>
              <p className="muted">{styles[preset.style]}</p>
              <p className="note">{preset.guidance}</p>
              <div className="actions"><button type="button" className="secondary"
                aria-pressed={selected === preset.id} onClick={() => onApply(preset)}>Apply {preset.title}</button></div>
            </li>)}
          </ul>
        </>}
      </>}
    </details>
    {selected && <div className="actions prompt-selection">
      <span className="muted" role="status">{active ? `Selected preset · ${active.title}` : 'A prompt preset is selected'}</span>
      <button type="button" className="secondary" onClick={onClear}>Clear preset</button>
    </div>}
  </section>;
}
