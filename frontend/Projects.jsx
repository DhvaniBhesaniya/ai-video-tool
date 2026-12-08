import React, {useEffect, useState} from 'react';
import {activeJob, api, jsonRequest, libraryUrl, videoApi, videoUrl} from './api.js';

const workspaceKey = 'studio-workspace-v1';
const statusLabels = {draft: 'Draft', queued: 'Queued', running: 'Rendering', failed: 'Failed', complete: 'Ready'};

export function renderDetails(render) {
  return [render?.width && render?.height ? `${render.width} × ${render.height}` : null,
    typeof render?.duration_seconds === 'number' ? `${render.duration_seconds.toFixed(1)} s` : null].filter(Boolean).join(' · ');
}

function oldDraft() {
  try {
    const saved = JSON.parse(localStorage.getItem(workspaceKey));
    if (saved && typeof saved.script === 'string') {
      return {...saved, audioEdit: {...saved.audioEdit, trim_start: 0, trim_end: null}};
    }
  } catch {
    // The old browser draft may be unavailable in this browser.
  }
  return null;
}

export function NameForm({label, action, initial = '', busy, submit}) {
  const [name, setName] = useState(initial);
  return <form className="name-form" onSubmit={async (event) => {
    event.preventDefault();
    if (name.trim() && await submit(name.trim()) && !initial) setName('');
  }}>
    <label>{label}<input type="text" required maxLength={100} value={name} onChange={(event) => setName(event.target.value)} /></label>
    <div className="actions"><button disabled={busy || !name.trim()} className="secondary">{action}</button></div>
  </form>;
}

export function DeleteButton({children, message, onDelete, disabled}) {
  return <button type="button" className="danger" disabled={disabled}
    onClick={() => {if (window.confirm(message)) onDelete();}}>{children}</button>;
}

function LegacyImports({afterImport}) {
  const [jobs, setJobs] = useState(null);
  const [picked, setPicked] = useState([]);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState('');

  async function previewImports() {
    setBusy(true);
    setMessage('');
    try {
      setJobs(await api('/api/imports/legacy'));
      setPicked([]);
    } catch (error) {
      setMessage(error.message);
    } finally {
      setBusy(false);
    }
  }

  async function importPicked() {
    setBusy(true);
    setMessage('');
    try {
      const result = await api('/api/imports/legacy', jsonRequest('POST', {ids: picked}));
      setJobs(await api('/api/imports/legacy'));
      setPicked(result.errors.map(({id}) => id));
      afterImport(result.project);
      const summary = result.videos.length ? `${result.videos.length} export(s) added to ${result.project.name}.` : '';
      setMessage([summary, ...result.errors.map(({id, message}) => `${jobs.find((item) => item.id === id)?.name ?? id}: ${message}`)].filter(Boolean).join(' '));
    } catch (error) {
      setMessage(error.message);
    } finally {
      setBusy(false);
    }
  }

  return <section className="panel legacy-panel" aria-labelledby="legacy-heading">
    <h2 id="legacy-heading">Previous studio exports</h2>
    <div className="actions"><button type="button" className="secondary" onClick={previewImports} disabled={busy}>Preview legacy imports</button></div>
    {jobs?.length === 0 && <p className="muted note">No completed legacy exports found.</p>}
    {Boolean(jobs?.length) && <>
      <p className="muted note">Selected exports are checked with FFprobe and copied into the library.</p>
      <ul className="legacy-list">
        {jobs.map((job) => <li key={job.id}><label><input type="checkbox" disabled={busy || job.imported || !job.available}
          checked={picked.includes(job.id)} onChange={(event) => setPicked(event.target.checked ? [...picked, job.id] : picked.filter((id) => id !== job.id))} />
          <span>{job.name}<small>{job.imported ? 'Imported' : job.available ? renderDetails(job) : 'MP4 missing'}</small></span>
        </label></li>)}
      </ul>
      <div className="actions"><button type="button" className="primary" onClick={importPicked} disabled={busy || !picked.length}>
        {busy ? 'Checking exports…' : 'Import selected'}
      </button></div>
    </>}
    {message && <p className="muted note" role="status">{message}</p>}
  </section>;
}

export function Projects({initialProject}) {
  const [projects, setProjects] = useState(null);
  const [projectId, setProjectId] = useState(initialProject);
  const [videoPage, setVideoPage] = useState(null);
  const [videoRefresh, setVideoRefresh] = useState(0);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [browserDraft] = useState(oldDraft);
  const project = projects?.find(({id}) => id === projectId) ?? projects?.[0];
  const videos = project && project.id === videoPage?.projectId ? videoPage.items : null;

  useEffect(() => {
    api('/api/projects').then(setProjects).catch((error) => setError(error.message));
  }, []);

  useEffect(() => {
    if (!project) return;
    let cancelled = false;
    let timer;
    async function refresh() {
      try {
        const items = await api(`/api/projects/${project.id}/videos`);
        if (cancelled) return;
        setVideoPage({projectId: project.id, items});
        if (items.some(({renders}) => renders.some(activeJob))) timer = setTimeout(refresh, 1300);
      } catch (error) {
        if (!cancelled) setError(error.message);
      }
    }
    refresh();
    return () => {cancelled = true; clearTimeout(timer);};
  }, [project, videoRefresh]);

  function chooseProject(id) {
    setProjectId(id);
    window.history.replaceState(null, '', libraryUrl(id));
  }

  async function perform(action) {
    setBusy(true);
    setError('');
    try {
      await action();
      return true;
    } catch (error) {
      setError(error.message);
      return false;
    } finally {
      setBusy(false);
    }
  }

  async function newVideo(name, draft) {
    const video = await api(`/api/projects/${project.id}/videos`, jsonRequest('POST', {name, draft}));
    if (draft) {
      try { localStorage.removeItem(workspaceKey); } catch { /* The original remains available in this browser. */ }
    }
    window.location.assign(videoUrl(project.id, video.id));
  }

  return <main>
    <div className="heading library-heading"><h1>Projects</h1>
      <a className="link-button" href={`/?settings=ai${project ? `&project=${project.id}` : ''}`}>AI settings</a>
    </div>
    {error && <p role="alert" className="notice library-error">{error}</p>}
    <div className="library">
      <section className="panel" aria-label="Project list">
        <NameForm label="Project name" action="Create project" busy={busy} submit={(name) => perform(async () => {
          const created = await api('/api/projects', jsonRequest('POST', {name}));
          setProjects((items) => [...(items ?? []), created]);
          chooseProject(created.id);
        })} />
        <ul className="project-list">
          {projects?.map((item) => <li key={item.id}>
            <button type="button" aria-pressed={item.id === project?.id} onClick={() => chooseProject(item.id)}>{item.name}</button>
          </li>)}
        </ul>
      </section>
      <section className="panel" aria-labelledby="videos-heading">
        <div className="panel-title"><h2 id="videos-heading">{project?.name ?? 'Videos'}</h2></div>
        {project ? <>
          <NameForm key={project.id} label="Video name" action="Add video" busy={busy} submit={(name) => perform(() => newVideo(name))} />
          <details className="project-renaming" key={`settings-${project.id}`}>
            <summary>Edit project</summary>
            <NameForm key={`${project.id}-${project.name}`} label="New project name" action="Save project name" initial={project.name}
              busy={busy} submit={(name) => perform(async () => {
                const renamed = await api(`/api/projects/${project.id}`, jsonRequest('PATCH', {name}));
                setProjects((items) => items.map((item) => item.id === renamed.id ? renamed : item));
              })} />
            <div className="actions"><DeleteButton disabled={busy || videos?.some((video) => video.renders.some(activeJob))}
              message={`Move “${project.name}” and all its videos, recordings, and renders to the studio Trash?`}
              onDelete={() => perform(async () => {
                await api(`/api/projects/${project.id}`, {method: 'DELETE'});
                const remaining = projects.filter((item) => item.id !== project.id);
                setProjects(remaining);
                chooseProject(remaining[0]?.id ?? null);
              })}>Delete project</DeleteButton></div>
          </details>
          {browserDraft && <div className="actions"><button type="button" className="secondary" disabled={busy}
            onClick={() => perform(() => newVideo('Imported browser draft', browserDraft))}>Import browser draft</button></div>}
          <ul className="video-list">
            {videos?.map((video) => {
              const ready = video.renders.find(({state}) => state === 'complete');
              const details = renderDetails(ready);
              return <li key={video.id}>
                <a href={videoUrl(project.id, video.id)}>{video.name}</a>
                <span className="muted">{statusLabels[video.status]}{details && ` · ${details}`}</span>
                <div className="actions">
                  {ready && <a className="link-button" href={`${videoUrl(project.id, video.id)}&render=${ready.id}#export-heading`}>Preview export</a>}
                  <button type="button" className="secondary" onClick={() => perform(() =>
                    api(`${videoApi(project.id, video.id)}/open-folder`, {method: 'POST'}))}>Open folder</button>
                </div>
                <details className="project-renaming video-actions">
                  <summary>Edit video</summary>
                  <NameForm key={`${video.id}-${video.name}`} label="New video name" action="Save video name" initial={video.name}
                    busy={busy} submit={(name) => perform(async () => {
                      await api(videoApi(project.id, video.id), jsonRequest('PATCH', {name}));
                      setVideoRefresh((count) => count + 1);
                    })} />
                  <div className="actions"><DeleteButton disabled={busy || video.renders.some(activeJob)}
                    message={`Move “${video.name}” and all its recordings and renders to the studio Trash?`}
                    onDelete={() => perform(async () => {
                      await api(videoApi(project.id, video.id), {method: 'DELETE'});
                      setVideoRefresh((count) => count + 1);
                    })}>Delete video</DeleteButton></div>
                </details>
              </li>;
            })}
          </ul>
          {videos?.length === 0 && <p className="muted">Add a video to start a draft.</p>}
        </> : <p className="muted">{projects ? 'Create a project to start adding videos.' : 'Loading projects…'}</p>}
      </section>
    </div>
    <LegacyImports afterImport={(imported) => {
      if (imported) {
        api('/api/projects').then((items) => {setProjects(items); chooseProject(imported.id);}).catch((error) => setError(error.message));
      }
    }} />
  </main>;
}
