import React, {useEffect, useImperativeHandle, useRef, useState} from 'react';
import {createRoot} from 'react-dom/client';
import {Video, sceneLabel} from '../renderer/Video.jsx';
import {AudioControls, SceneControls, initialAudioEdit, sceneVisual} from './ProductionControls.jsx';
import {activeJob, api, jsonRequest, libraryUrl, videoApi} from './api.js';
import {DeleteButton, NameForm, Projects, renderDetails} from './Projects.jsx';
import {useDraft} from './useDraft.js';
import {AISettings} from './AISettings.jsx';
import {PromptLibrary} from './PromptLibrary.jsx';
import './studio.css';

const sample = 'Why is it so hard to start? When your brain expects discomfort, it reaches for a quick reward. You scroll on your phone. Instead of tackling the whole checklist, set a timer. Then climb one small step at a time.';

function directorFields(director) {
  if (director === 'rules') return {planner: 'rules'};
  if (director === 'fast' || director === 'quality') return {planner: 'ollama', model_tier: director};
  return {planner: 'provider', provider_id: director};
}
const requestPlan = (script, aspect, resolution, style, director, preset) => api('/api/storyboard',
  jsonRequest('POST', {script, aspect, resolution, style, prompt_preset: preset, ...directorFields(director)}));
const maxScript = 16000;
const renderFiles = {'video.mp4': 'MP4', 'captions.srt': 'Captions', 'storyboard.json': 'Storyboard',
  'qc.json': 'QC report', 'manifest.json': 'Asset manifest', 'settings.json': 'Render settings'};

function PreviewPlayer({plan, ref}) {
  const [frame, setFrame] = useState(0);
  const [playing, setPlaying] = useState(false);
  const position = useRef(0);
  const last = plan.duration_in_frames - 1;

  function seek(next) {
    position.current = next;
    setFrame(next);
  }

  useImperativeHandle(ref, () => ({
    seekTo(next) {
      setPlaying(false);
      seek(next);
    },
  }), []);
  useEffect(() => {
    if (!playing) return;
    const beginning = performance.now();
    const initial = position.current === last ? 0 : position.current;
    const timer = setInterval(() => {
      const next = Math.min(last, initial + Math.floor((performance.now() - beginning) * plan.fps / 1000));
      seek(next);
      if (next === last) setPlaying(false);
    }, 1000 / plan.fps);
    return () => clearInterval(timer);
  }, [playing, last, plan.fps]);

  return <div className="player">
    <Video plan={plan} frame={frame} />
    <div className="transport">
      <button type="button" onClick={() => setPlaying(!playing)}>{playing ? 'Pause' : 'Play'}</button>
      <input type="range" aria-label="Preview position" min="0" max={last} value={frame}
        onChange={(event) => {setPlaying(false); seek(Number(event.target.value));}} />
      <span>{(frame / plan.fps).toFixed(1)} s</span>
    </div>
  </div>;
}

function Studio({project, video, revision, saved, initialRender, ai}) {
  const endpoint = videoApi(project.id, video.id);
  const [videoName, setVideoName] = useState(video.name);
  const [managing, setManaging] = useState(false);
  const [manageError, setManageError] = useState(null);
  const [script, setScript] = useState(saved.script);
  const [aspect, setAspect] = useState(saved.aspect ?? '16:9');
  const [resolution, setResolution] = useState(saved.resolution ?? '720p');
  const [style, setStyle] = useState(saved.style ?? 'stickman');
  const [promptPreset, setPromptPreset] = useState(saved.promptPreset ?? null);
  const [director, setDirector] = useState(saved.director ?? ai.default);
  const [voice, setVoice] = useState(saved.voice ?? 'none');
  const [music, setMusic] = useState(saved.music ?? 'calm');
  const [soundEffects, setSoundEffects] = useState(saved.soundEffects ?? true);
  const [audioEdit, setAudioEdit] = useState({...initialAudioEdit, ...saved.audioEdit});
  const [audio, setAudio] = useState(saved.recording);
  const [uploading, setUploading] = useState(false);
  const [leaving, setLeaving] = useState(false);
  const [health, setHealth] = useState(null);
  const [plan, setPlan] = useState(saved.plan ?? null);
  const [selected, setSelected] = useState(saved.plan?.scenes[0]?.id ?? null);
  const [revising, setRevising] = useState(false);
  const [planning, setPlanning] = useState(!saved.plan && Boolean(saved.script.trim()));
  const [submitting, setSubmitting] = useState(false);
  const [renders, setRenders] = useState(video.renders);
  const [renderId, setRenderId] = useState(video.renders.find(({id}) => id === initialRender)?.id ?? video.renders[0]?.id);
  const [job, setJob] = useState(null);
  const [error, setError] = useState('');
  const player = useRef(null);
  const draftChanged = plan && (plan.script !== script || plan.style !== style || plan.previewDirector !== director ||
    (plan.prompt_preset ?? null) !== promptPreset);
  const short = Number.parseInt(resolution);
  const long = short * 16 / 9;
  const viewPlan = plan && {...plan, aspect, width: aspect === '9:16' ? short : long, height: aspect === '9:16' ? long : short};
  const busy = submitting || renders.some(activeJob);
  const wordCount = script.trim().split(/\s+/).filter(Boolean).length;
  const exportReady = health?.export_ready;
  const chosenProvider = ai.providers.find(({id}) => id === director);
  const legacyDirector = director === 'fast' || director === 'quality';
  const {save, saveError, saving, dirty} = useDraft(`${endpoint}/draft`, revision, saved,
    {script, aspect, resolution, style, promptPreset, director, voice, music, soundEffects, audioEdit, plan, recording: audio}, uploading);

  useEffect(() => {
    api('/api/health').then((status) => {
      setHealth(status);
      if (saved.voice == null) {
        setVoice(status.voices.kokoro ? 'kokoro' : status.voices.windows ? 'windows' : 'none');
      }
      if (!saved.plan && saved.script.trim()) return requestPlan(saved.script, aspect, resolution, style, 'rules', promptPreset);
    }).then((nextPlan) => {
      if (nextPlan) {
        setPlan({...nextPlan, previewDirector: 'rules'});
        setSelected(nextPlan.scenes[0]?.id);
      }
    }).catch((error) => setError(error.message)).finally(() => setPlanning(false));
  }, []);

  const pendingRender = renders.find(activeJob)?.id;
  const watchedRender = pendingRender || renderId;
  useEffect(() => {
    if (!watchedRender) return;
    let alive = true;
    let timer;
    async function poll() {
      try {
        const status = await api(`${endpoint}/renders/${watchedRender}`);
        if (!alive) return;
        if (watchedRender === renderId) setJob(status);
        setRenders((items) => items.map((item) => item.id === status.id ? status : item));
        if (activeJob(status)) {
          timer = setTimeout(poll, 850);
        }
      } catch (error) {
        if (alive) setError(error.message);
      }
    }
    poll();
    return () => { alive = false; clearTimeout(timer); };
  }, [endpoint, renderId, watchedRender]);

  useEffect(() => {
    if (!renderId || renderId === watchedRender) return;
    let alive = true;
    api(`${endpoint}/renders/${renderId}`).then((status) => {if (alive) setJob(status);})
      .catch((error) => {if (alive) setError(error.message);});
    return () => {alive = false;};
  }, [endpoint, renderId, watchedRender]);

  function attachRecording(recording) {
    setAudio(recording);
    setAudioEdit((current) => ({...current, trim_start: 0, trim_end: null}));
  }

  async function uploadRecording(event) {
    const file = event.target.files[0];
    event.target.value = '';
    if (!file) return;
    setUploading(true);
    setError('');
    try {
      const body = new FormData();
      body.append('recording', file);
      attachRecording(await api(`${endpoint}/recording`, {method: 'POST', body}));
    } catch (error) {
      setError(error.message);
    } finally {
      setUploading(false);
    }
  }

  async function leaveEditor(url) {
    setLeaving(true);
    try {
      await save();
      window.location.assign(url);
    } catch {
      setLeaving(false);
    }
  }

  async function manageItem(action, area = 'video') {
    setManaging(true);
    setManageError(null);
    try {
      await action();
      return true;
    } catch (error) {
      setManageError({area, message: error.message});
      return false;
    } finally {
      setManaging(false);
    }
  }

  async function deleteVideo() {
    setLeaving(true);
    const removed = await manageItem(async () => {
      await save();
      await api(endpoint, {method: 'DELETE'});
      window.location.replace(libraryUrl(project.id));
    });
    if (!removed) setLeaving(false);
  }

  async function preview() {
    setPlanning(true);
    setError('');
    try {
      const nextPlan = await requestPlan(script, aspect, resolution, style, director, promptPreset);
      setPlan({...nextPlan, previewDirector: director});
      setSelected(nextPlan.scenes[0]?.id);
      player.current?.seekTo(0);
    } catch (error) {
      setError(error.message);
    } finally {
      setPlanning(false);
    }
  }

  function selectScene(id) {
    const scene = plan.scenes.find((item) => item.id === id);
    if (scene) {
      setSelected(id);
      player.current?.seekTo(scene.start);
    }
  }

  function updateScene(id, changes) {
    setPlan((current) => ({
      ...current, edited: true, scenes: current.scenes.map((scene) => scene.id === id ? {...scene, ...changes} : scene),
    }));
  }

  async function regenerate() {
    const index = plan.scenes.findIndex((scene) => scene.id === selected);
    if (index < 0) return;
    const scene = plan.scenes[index];
    setRevising(true);
    setError('');
    try {
      const result = await api('/api/scenes/regenerate', {
        method: 'POST', headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({
          ...directorFields(director), style: plan.style, prompt_preset: promptPreset, narration: scene.narration,
          previous: plan.scenes[index - 1]?.narration.slice(0, 500) ?? '',
          following: plan.scenes[index + 1]?.narration.slice(0, 500) ?? '',
          current: sceneVisual(scene),
        }),
      });
      updateScene(scene.id, result);
    } catch (error) {
      setError(error.message);
    } finally {
      setRevising(false);
    }
  }

  async function exportVideo() {
    setSubmitting(true);
    setError('');
    try {
      await save();
      const body = new FormData();
      body.append('project_id', project.id);
      body.append('video_id', video.id);
      body.append('script', script);
      body.append('aspect', aspect);
      body.append('resolution', resolution);
      body.append('style', style);
      if (promptPreset) body.append('prompt_preset', promptPreset);
      for (const [name, value] of Object.entries(directorFields(director))) body.append(name, value);
      body.append('voice', voice);
      body.append('music', music);
      body.append('sound_effects', String(soundEffects));
      const mix = audio ? audioEdit : {...audioEdit, trim_start: 0, trim_end: null};
      body.append('audio_edit', JSON.stringify(mix));
      if (plan && !draftChanged) {
        body.append('reviewed_storyboard', JSON.stringify({
          planner: plan.planner, director_model: plan.director_model,
          director_provider: plan.director_provider, planner_note: plan.planner_note,
          prompt_preset: plan.prompt_preset,
          scenes: plan.scenes.map((scene) => ({narration: scene.narration, visual: sceneVisual(scene)})),
        }));
      }
      if (audio) body.append('recording_id', audio.id);
      const nextJob = await api('/api/jobs', {method: 'POST', body});
      setRenders((items) => [nextJob, ...items]);
      setJob(nextJob);
      setRenderId(nextJob.id);
    } catch (error) {
      setError(error.message);
    } finally {
      setSubmitting(false);
    }
  }

  const displayedJob = job?.id === renderId ? job : null;
  const renderName = displayedJob?.name ?? `Render ${renders.length - renders.findIndex(({id}) => id === renderId)}`;
  useEffect(() => {
    if (initialRender && window.location.hash === '#export-heading') {
      document.getElementById('export-heading')?.scrollIntoView();
    }
  }, [initialRender]);

  return <main>
      <div className="heading">
        <div className="actions editor-nav">
          <button type="button" className="secondary" disabled={uploading || leaving} onClick={() => leaveEditor(libraryUrl(project.id))}>Back to projects</button>
          <button type="button" className="secondary" disabled={uploading || leaving} onClick={() => leaveEditor(`/?settings=ai&project=${project.id}&video=${video.id}`)}>AI settings</button>
          <button type="button" className="secondary" onClick={() => api(`${endpoint}/open-folder`, {method: 'POST'})
            .catch((error) => setError(error.message))}>Open video folder</button>
          <span className="muted" role="status">{saving ? 'Saving draft…' : saveError ? 'Draft needs attention' : dirty ? 'Unsaved draft' : 'Draft saved'}</span>
        </div>
        <p>{project.name}</p>
        <h1>{videoName}</h1>
        <details className="project-renaming" inert={leaving}>
          <summary>Edit video</summary>
          <NameForm key={videoName} label="New video name" action="Save video name" initial={videoName} busy={managing}
            submit={(name) => manageItem(async () => setVideoName((await api(endpoint, jsonRequest('PATCH', {name}))).name))} />
          <div className="actions"><DeleteButton disabled={managing || busy || uploading}
            message={`Move “${videoName}” and all its recordings and renders to the studio Trash?`} onDelete={deleteVideo}>Delete video</DeleteButton></div>
        </details>
        {manageError?.area === 'video' && <p className="notice" role="alert">{manageError.message}</p>}
        {saveError && <div className="actions"><p className="notice" role="alert">{saveError.message}</p>
          {saveError.status !== 409 && <button type="button" className="secondary" onClick={() => save().catch(() => {})}>Retry save</button>}</div>}
      </div>
      <div className="workspace" inert={leaving}>
        <section className="panel editor" aria-labelledby="script-heading">
          <div className="panel-title"><h2 id="script-heading">Script</h2><span className="muted">{wordCount} words</span></div>
          <textarea aria-label="Script" value={script} maxLength={maxScript} onChange={(event) => setScript(event.target.value)} spellCheck />
          {!script && <div className="actions"><button type="button" className="secondary" onClick={() => setScript(sample)}>Use sample script</button></div>}
          <div className="settings">
            <label>Visual style
              <select value={style} onChange={(event) => {setStyle(event.target.value); setPromptPreset(null);}}>
                <option value="stickman">Stickman</option>
                <option value="whiteboard">Whiteboard</option>
                <option value="motion_graphics">Motion Graphics</option>
                <option value="kinetic_typography">Kinetic Typography</option>
              </select>
            </label>
            <label>Format
              <select value={aspect} onChange={(event) => setAspect(event.target.value)}>
                <option value="16:9">Landscape · 16:9</option>
                <option value="9:16">Portrait · 9:16</option>
              </select>
            </label>
            <label>Resolution
              <select value={resolution} onChange={(event) => setResolution(event.target.value)}>
                <option value="720p">720p</option><option value="1080p">1080p</option>
              </select>
            </label>
            <label>Director
              <select aria-label="Director" value={director} onChange={(event) => setDirector(event.target.value)}>
                <option value="rules">Offline rules</option>
                {ai.providers.filter((item) => item.enabled || item.id === director).map((item) =>
                  <option key={item.id} value={item.id} disabled={!item.enabled}>{item.name}{item.scope === 'hosted' ? ' · Hosted' : ' · Local'}</option>)}
                {legacyDirector && <option value={director} disabled={!health?.ollama[director]}>Ollama · {director === 'fast' ? 'Fast' : 'Quality'}</option>}
                {director !== 'rules' && !legacyDirector && !chosenProvider && <option value={director} disabled>Unavailable provider</option>}
              </select>
            </label>
            <label>Narrator
              <select value={voice} onChange={(event) => setVoice(event.target.value)} disabled={Boolean(audio)}>
                <option value="windows" disabled={!health?.voices.windows}>Windows voice</option>
                <option value="kokoro" disabled={!health?.voices.kokoro}>Heart · US English</option>
                <option value="kokoro_michael" disabled={!health?.voices.kokoro_michael}>Michael · US English</option>
                <option value="kokoro_emma" disabled={!health?.voices.kokoro_emma}>Emma · UK English</option>
                <option value="none">Silent</option>
              </select>
            </label>
            <label>Background music
              <select value={music} onChange={(event) => setMusic(event.target.value)}>
                <option value="calm">Calm</option><option value="upbeat">Upbeat</option>
                <option value="wonder">Wonder</option><option value="none">None</option>
              </select>
            </label>
          </div>
          <PromptLibrary selected={promptPreset} onApply={(preset) => {
            setStyle(preset.style);
            setPromptPreset(preset.id);
          }} onClear={() => setPromptPreset(null)} />
          {chosenProvider?.scope === 'hosted' && <p className="muted note">Storyboard requests send script text to {chosenProvider.name}.</p>}
          <label className="sound-setting">
            <input type="checkbox" checked={soundEffects} onChange={(event) => setSoundEffects(event.target.checked)} />
            Scene sound effects
          </label>
          <label className="upload">Use a recording <span>Optional</span>
            <input type="file" accept="audio/*,.wav,.mp3,.m4a,.flac,.ogg,.aac" disabled={uploading} onChange={uploadRecording} />
          </label>
          {uploading && <p className="muted note" role="status">Saving recording…</p>}
          {audio && <div className="actions recording-actions"><span>{audio.name}</span>
            <button type="button" className="secondary" disabled={uploading} onClick={() => attachRecording(null)}>Remove recording</button></div>}
          <p className="muted note">{audio ? 'Your recording replaces the narrator. Caption timing is estimated for recordings.' : 'Narration and music are added during export.'}</p>
          <AudioControls edit={audioEdit} setEdit={setAudioEdit} hasRecording={Boolean(audio)} music={music} effects={soundEffects} />
          <div className="actions">
            <button type="button" className="secondary" disabled={planning || revising || !wordCount} onClick={preview}>{planning ? 'Planning…' : 'Update storyboard'}</button>
            <button type="button" className="primary" disabled={!exportReady || !wordCount || busy || planning || revising || uploading || managing || plan?.edited && draftChanged} onClick={exportVideo}>{busy ? 'Exporting…' : 'Export MP4'}</button>
          </div>
          {health && !exportReady && <p className="notice">Export setup required: {Object.entries(health.tools).filter(([, ready]) => !ready).map(([name]) => name).join(', ')}.</p>}
          {error && <p className="notice" role="alert">{error}</p>}
        </section>
        <section className="panel preview" aria-labelledby="preview-heading">
          <div className="panel-title">
            <h2 id="preview-heading">Storyboard preview</h2>
            {plan && <span className="muted">{(plan.duration_in_frames / plan.fps).toFixed(1)} s · {aspect}</span>}
          </div>
          <div className={`preview-screen ${aspect === '9:16' ? 'vertical' : ''}`}>
            {viewPlan ? <PreviewPlayer key={JSON.stringify([plan.script, plan.style, plan.director_model])}
              ref={player} plan={viewPlan} /> : <p>{planning ? 'Building storyboard…' : 'Update the storyboard to preview it.'}</p>}
          </div>
          {plan?.director_model && <p className="muted note">Directed by {plan.director_provider ? `${plan.director_provider.name} · ` : ''}{plan.director_model}</p>}
          {plan?.planner_note && <p className="muted note" role="status">{plan.planner_note}</p>}
          {draftChanged && <p className="muted note">Update the storyboard to preview your edits.</p>}
          {plan && <ol className="scenes" aria-label="Scenes">
            {plan.scenes.map((scene, index) => <li key={scene.id}>
              <button type="button" onClick={() => selectScene(scene.id)} title={scene.narration} aria-pressed={scene.id === selected}>
                <span className="scene-index">{index + 1}</span>
                <span><strong>{sceneLabel(scene, plan.style)}</strong><small>{(scene.start / plan.fps).toFixed(1)} s</small></span>
              </button>
            </li>)}
          </ol>}
          {plan && <SceneControls plan={plan} selected={selected} selectScene={selectScene} updateScene={updateScene}
            regenerate={regenerate} blocked={Boolean(draftChanged) || planning || revising} revising={revising} />}
        </section>
      </div>
      {renders.length > 0 && <section className="panel export" aria-labelledby="export-heading" inert={leaving}>
        <div className="panel-title"><h2 id="export-heading">Render history</h2><span role="status" className={displayedJob?.state === 'failed' ? 'notice' : 'muted'}>{displayedJob?.message}</span></div>
        <label className="render-picker">Export revision <select value={renderId} onChange={(event) => setRenderId(event.target.value)}>
          {renders.map((item, index) => <option key={item.id} value={item.id}>
            {`${item.name ?? `Render ${renders.length - index}`} · ${item.state === 'complete' ? renderDetails(item) || 'Ready' : item.state}`}
          </option>)}
        </select></label>
        {displayedJob?.scenes && <p className="muted note">{displayedJob.scenes.rendered} rendered · {displayedJob.scenes.reused} reused</p>}
        {displayedJob?.files?.['video.mp4'] && <video key={displayedJob.id} controls preload="metadata" src={displayedJob.files['video.mp4']} />}
        {displayedJob && <>
          <div className="downloads">
            {Object.entries(renderFiles).filter(([file]) => displayedJob.files?.[file]).map(([file, label]) =>
              <a key={file} href={displayedJob.files[file]} download={file}>{label} ↓</a>)}
          </div>
          <div className="actions">
            <button type="button" className="secondary" onClick={() => api(`${endpoint}/renders/${displayedJob.id}/open-folder`,
              {method: 'POST'}).catch((error) => setError(error.message))}>Open render folder</button>
          </div>
          <details className="project-renaming" key={displayedJob.id}>
            <summary>Edit render</summary>
            <NameForm key={renderName} label="New render name" action="Save render name" initial={renderName}
              busy={managing || activeJob(displayedJob)} submit={(name) => manageItem(async () => {
                const id = displayedJob.id;
                const updated = await api(`${endpoint}/renders/${id}`, jsonRequest('PATCH', {name}));
                setRenders((items) => items.map((item) => item.id === id ? {...item, ...updated} : item));
                setJob((current) => current?.id === id ? {...current, ...updated} : current);
              }, 'render')} />
            <div className="actions"><DeleteButton disabled={managing || activeJob(displayedJob)}
              message={`Move “${renderName}” and its export files to the studio Trash?`}
              onDelete={() => manageItem(async () => {
                const id = displayedJob.id;
                await api(`${endpoint}/renders/${id}`, {method: 'DELETE'});
                setRenders((items) => items.filter((item) => item.id !== id));
                setRenderId((current) => current === id ? renders.find((item) => item.id !== id)?.id : current);
                setJob((current) => current?.id === id ? null : current);
              }, 'render')}>Delete render</DeleteButton></div>
          </details>
          {manageError?.area === 'render' && <p className="notice" role="alert">{manageError.message}</p>}
        </>}
      </section>}
  </main>;
}

function VideoPage({projectId, videoId, renderId}) {
  const [page, setPage] = useState(null);
  const [error, setError] = useState('');
  useEffect(() => {
    const aiSettings = api('/api/ai/providers').catch(() => ({default: 'rules', providers: []}));
    Promise.all([api('/api/projects'), api(videoApi(projectId, videoId)), aiSettings]).then(([projects, item, ai]) => {
      const project = projects.find(({id}) => id === projectId);
      if (!project) throw new Error('Project was not found.');
      setPage({project, ...item, ai});
    }).catch((error) => setError(error.message));
  }, [projectId, videoId]);
  if (page) return <Studio project={page.project} video={page.video} revision={page.revision} saved={page.draft} ai={page.ai} initialRender={renderId} />;
  return <main><p role={error ? 'alert' : 'status'}>{error || 'Loading video…'}</p>{error && <a href={libraryUrl(projectId)}>Back to projects</a>}</main>;
}

const query = new URLSearchParams(window.location.search);
const projectId = query.get('project');
const videoId = query.get('video');
createRoot(document.getElementById('root')).render(<>
  <header className="topbar">
    <div className="brand"><span className="brand-icon" aria-hidden="true">▷</span> Local AI Video Studio</div>
    <div className="mode"><span aria-hidden="true" /> On this computer</div>
  </header>
  {query.get('settings') === 'ai' ? <AISettings projectId={projectId} returnVideo={videoId} /> : projectId && videoId
    ? <VideoPage projectId={projectId} videoId={videoId} renderId={query.get('render')} /> : <Projects initialProject={projectId} />}
</>);
