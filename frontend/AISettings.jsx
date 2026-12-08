import React, {useEffect, useState} from 'react';
import {api, jsonRequest, libraryUrl} from './api.js';
import {DeleteButton} from './Projects.jsx';

const newProfile = {name: '', scope: 'local', adapter: 'ollama', base_url: 'http://127.0.0.1:11434', model: '', enabled: true};
const descriptions = {
  ollama: {scope: 'local', adapter: 'ollama', base_url: 'http://127.0.0.1:11434'},
  localOpenAI: {scope: 'local', adapter: 'openai', base_url: 'http://127.0.0.1:11434/v1'},
  hostedOpenAI: {scope: 'hosted', adapter: 'openai', base_url: 'https://api.openai.com/v1'},
};

function ProviderForm({profile, onSaved, onRemoved}) {
  const {id, has_key: hasKey, ...fields} = profile ?? newProfile;
  const [form, setForm] = useState(fields);
  const [key, setKey] = useState('');
  const [clearKey, setClearKey] = useState(false);
  const [makeDefault, setMakeDefault] = useState(false);
  const [models, setModels] = useState([]);
  const [working, setWorking] = useState('');
  const [result, setResult] = useState(null);
  const type = form.scope === 'hosted' ? 'hostedOpenAI' : form.adapter === 'ollama' ? 'ollama' : 'localOpenAI';
  const canSubmit = !working && form.name.trim() && form.base_url.trim();
  const sameEndpoint = profile && profile.scope === form.scope && profile.adapter === form.adapter &&
    profile.base_url === form.base_url.replace(/\/+$/, '');

  function change(name, value) {
    setForm((current) => ({...current, [name]: value}));
    setResult(null);
    if (name === 'base_url') setModels([]);
    if (name === 'enabled' && !value) setMakeDefault(false);
  }

  async function perform(action) {
    const payload = {...form, api_key: key || null, clear_key: clearKey};
    setWorking(action);
    setResult(null);
    try {
      if (action === 'delete') {
        onRemoved(await api(`/api/ai/providers/${id}`, {method: 'DELETE'}));
      } else if (action === 'save') {
        const url = id ? `/api/ai/providers/${id}` : '/api/ai/providers';
        const settings = await api(url, jsonRequest(id ? 'PUT' : 'POST', {...payload, make_default: makeDefault}));
        setKey('');
        setClearKey(false);
        setMakeDefault(false);
        onSaved(settings, id ?? settings.providers.at(-1).id);
        setResult({text: 'Provider saved.'});
      } else if (action === 'models') {
        const response = await api('/api/ai/models', jsonRequest('POST', {...payload, id}));
        setModels(response.models);
        setResult({text: response.models.length ? `${response.models.length} models available. Choose one in the Model field.` : 'The server reported no models.'});
      } else {
        const response = await api('/api/ai/test', jsonRequest('POST', {...payload, id}));
        setResult({text: `${response.message} Responding model ${response.model}.`});
      }
    } catch (error) {
      setResult({error: true, text: error.message});
    } finally {
      setWorking('');
    }
  }

  return <form className="provider-form" onSubmit={(event) => {event.preventDefault(); perform('save');}}>
    <fieldset disabled={Boolean(working)}>
      <div className="settings">
        <label>Provider name <input type="text" value={form.name} required maxLength={100}
          onChange={(event) => change('name', event.target.value)} /></label>
        <label>Connection type <select value={type} onChange={(event) => {
          setForm({...form, ...descriptions[event.target.value], model: ''});
          setKey(''); setModels([]); setResult(null);
        }}>
          <option value="ollama">Local Ollama</option><option value="localOpenAI">Local OpenAI-compatible</option>
          <option value="hostedOpenAI">Hosted OpenAI-compatible</option>
        </select></label>
        <label>Server base URL <input type="url" value={form.base_url} required maxLength={500}
          onChange={(event) => change('base_url', event.target.value)} /></label>
        <label>Model <input type="text" list="provider-models" value={form.model} maxLength={200}
          placeholder={form.adapter === 'ollama' ? 'Automatic local model' : 'Model ID'}
          onChange={(event) => change('model', event.target.value)} />
          <datalist id="provider-models">{models.map((model) => <option key={model} value={model} />)}</datalist>
        </label>
        <label>API key <input type="password" autoComplete="new-password" value={key} maxLength={8192}
          placeholder={hasKey && sameEndpoint ? 'Key saved' : form.scope === 'hosted' ? 'Required for hosted AI' : 'Optional'}
          onChange={(event) => {setKey(event.target.value); setClearKey(false); setResult(null);}} /></label>
      </div>
      {form.adapter === 'openai' && <p className="muted note">Use the base URL that serves <code>/chat/completions</code>, often ending in <code>/v1</code>.</p>}
      {form.scope === 'hosted' && <p className="muted note">When you use this provider in the editor, it receives the script text needed to plan scenes.</p>}
      {hasKey && sameEndpoint && <label className="sound-setting"><input type="checkbox" checked={clearKey}
        onChange={(event) => {setClearKey(event.target.checked); setKey(''); setResult(null);}} />Remove saved key</label>}
      <label className="sound-setting"><input type="checkbox" checked={form.enabled} onChange={(event) => change('enabled', event.target.checked)} />Enable this provider</label>
      <label className="sound-setting"><input type="checkbox" checked={makeDefault} disabled={!form.enabled}
        onChange={(event) => setMakeDefault(event.target.checked)} />Use as default for new videos</label>
      <div className="actions">
        <button type="button" className="secondary" disabled={!canSubmit} onClick={() => perform('models')}>Refresh models</button>
        <button type="button" className="secondary" disabled={!canSubmit} onClick={() => perform('test')}>Test Connection</button>
        <button type="submit" className="primary" disabled={!canSubmit}>Save provider</button>
        {id && <DeleteButton message={`Delete “${profile.name}” and its saved API key from the studio?`}
          onDelete={() => perform('delete')}>Delete provider</DeleteButton>}
      </div>
    </fieldset>
    {working && <p role="status" className="muted note">{{test: 'Testing model…', models: 'Loading models…', save: 'Saving provider…', delete: 'Deleting provider…'}[working]}</p>}
    {result && <p role={result.error ? 'alert' : 'status'} className={result.error ? 'notice' : 'muted note'}>{result.text}</p>}
  </form>;
}

export function AISettings({projectId, returnVideo}) {
  const [settings, setSettings] = useState(null);
  const [selected, setSelected] = useState(null);
  const [error, setError] = useState('');
  const profile = settings?.providers.find(({id}) => id === (selected ?? settings.default)) ??
    (selected === null ? settings?.providers[0] : undefined);
  useEffect(() => {
    api('/api/ai/providers').then(setSettings).catch((error) => setError(error.message));
  }, []);

  async function useRules() {
    try {
      setSettings(await api('/api/ai/default', jsonRequest('POST', {id: 'rules'})));
      setError('');
    } catch (error) {
      setError(error.message);
    }
  }

  return <main>
    <div className="heading"><a className="link-button" href={returnVideo ? `/?project=${projectId}&video=${returnVideo}` : libraryUrl(projectId)}>
      {returnVideo ? 'Back to video' : 'Back to projects'}</a><h1>AI Providers</h1></div>
    {error && <p className="notice library-error" role="alert">{error}</p>}
    {settings ? <div className="library">
      <section className="panel" aria-label="Saved AI providers">
        <div className="panel-title"><h2>Providers</h2></div>
        <div className="actions"><button type="button" className="secondary" onClick={() => setSelected('new')}>Add provider</button></div>
        <ul className="project-list">
          {settings.providers.map((item) => <li key={item.id}>
            <button type="button" aria-pressed={profile?.id === item.id} onClick={() => setSelected(item.id)}>{item.name}
              <small>{item.scope === 'local' ? 'Local' : 'Hosted'} · {item.id === settings.default ? 'Default' : item.enabled ? 'Enabled' : 'Disabled'}</small>
            </button>
          </li>)}
        </ul>
        <div className="actions"><button type="button" className="secondary" disabled={settings.default === 'rules'} onClick={useRules}>
          {settings.default === 'rules' ? 'Offline rules are the default' : 'Use offline rules by default'}
        </button></div>
      </section>
      <section className="panel" aria-label="Edit AI provider">
        <div className="panel-title"><h2>{profile ? profile.name : 'New provider'}</h2></div>
        <ProviderForm key={profile?.id ?? 'new'} profile={profile}
          onSaved={(updated, id) => {setSettings(updated); setSelected(id);}}
          onRemoved={(updated) => {setSettings(updated); setSelected(null);}} />
      </section>
    </div> : !error && <p className="muted">Loading AI settings…</p>}
  </main>;
}
