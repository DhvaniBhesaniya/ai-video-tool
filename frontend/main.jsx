import React, {useEffect, useImperativeHandle, useRef, useState} from 'react';
import {createRoot} from 'react-dom/client';
import {Video, sceneLabel} from '../renderer/Video.jsx';
import {AudioControls, SceneControls, initialAudioEdit, sceneVisual} from './ProductionControls.jsx';
import './studio.css';

const sample = 'Why is it so hard to start? When your brain expects discomfort, it reaches for a quick reward. You scroll on your phone. Instead of tackling the whole checklist, set a timer. Then climb one small step at a time.';

async function api(url, options) {
  const response = await fetch(url, options);
  const data = await response.json();
  if (!response.ok) {
    throw new Error(typeof data.detail === 'string' ? data.detail : data.detail?.[0]?.msg ?? 'The request failed.');
  }
  return data;
}

const directorFields = (director) => ({
  planner: director === 'rules' ? 'rules' : 'ollama',
  model_tier: director === 'fast' ? 'fast' : 'quality',
});
const requestPlan = (script, aspect, resolution, style, director) => api('/api/storyboard', {
  method: 'POST', headers: {'Content-Type': 'application/json'},
  body: JSON.stringify({script, aspect, resolution, style, ...directorFields(director)}),
});
const active = (job) => ['queued', 'running'].includes(job?.state);
const maxScript = 16000;
const workspaceKey = 'studio-workspace-v1';

function storedWorkspace() {
  try {
    return JSON.parse(localStorage.getItem(workspaceKey)) ?? {};
  } catch {
    return {};
  }
}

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

function Studio() {
  const [saved] = useState(storedWorkspace);
  const [script, setScript] = useState(saved.script ?? sample);
  const [aspect, setAspect] = useState(saved.aspect ?? '16:9');
  const [resolution, setResolution] = useState(saved.resolution ?? '720p');
  const [style, setStyle] = useState(saved.style ?? 'stickman');
  const [director, setDirector] = useState(saved.director ?? 'rules');
  const [voice, setVoice] = useState(saved.voice ?? 'none');
  const [music, setMusic] = useState(saved.music ?? 'calm');
  const [soundEffects, setSoundEffects] = useState(saved.soundEffects ?? true);
  const [audioEdit, setAudioEdit] = useState({...initialAudioEdit, ...saved.audioEdit, trim_start: 0, trim_end: null});
  const [audio, setAudio] = useState(null);
  const [health, setHealth] = useState(null);
  const [plan, setPlan] = useState(saved.plan ?? null);
  const [selected, setSelected] = useState(saved.plan?.scenes[0]?.id ?? null);
  const [revising, setRevising] = useState(false);
  const [planning, setPlanning] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [job, setJob] = useState(null);
  const [pollingId, setPollingId] = useState(() => sessionStorage.getItem('studio-export'));
  const [error, setError] = useState('');
  const player = useRef(null);
  const draftChanged = plan && (plan.script !== script || plan.style !== style || plan.previewDirector !== director);
  const short = Number.parseInt(resolution);
  const long = short * 16 / 9;
  const viewPlan = plan && {...plan, aspect, width: aspect === '9:16' ? short : long, height: aspect === '9:16' ? long : short};
  const busy = submitting || Boolean(pollingId);
  const wordCount = script.trim().split(/\s+/).filter(Boolean).length;
  const exportReady = health?.export_ready;

  useEffect(() => {
    setPlanning(true);
    api('/api/health').then((status) => {
      setHealth(status);
      if (saved.voice !== 'none' && !status.voices[saved.voice]) {
        setVoice(status.voices.kokoro ? 'kokoro' : status.voices.windows ? 'windows' : 'none');
      }
      if (saved.director == null) setDirector(status.ollama.ready ? 'quality' : 'rules');
      if (!saved.plan) return requestPlan(script, aspect, resolution, style, 'rules');
    }).then((nextPlan) => {
      if (nextPlan) {
        setPlan({...nextPlan, previewDirector: 'rules'});
        setSelected(nextPlan.scenes[0]?.id);
      }
    }).catch((error) => setError(error.message)).finally(() => setPlanning(false));
  }, []);

  useEffect(() => {
    const save = setTimeout(() => {
      try {
        localStorage.setItem(workspaceKey, JSON.stringify({script, aspect, resolution, style, director, plan, voice, music, soundEffects, audioEdit}));
      } catch {
        // Storage can be unavailable in private browser sessions.
      }
    }, 300);
    return () => clearTimeout(save);
  }, [script, aspect, resolution, style, director, plan, voice, music, soundEffects, audioEdit]);

  useEffect(() => {
    if (!pollingId) return;
    let alive = true;
    let timer;
    async function poll() {
      try {
        const status = await api(`/api/jobs/${pollingId}`);
        if (!alive) return;
        setJob(status);
        if (active(status)) {
          timer = setTimeout(poll, 850);
        } else {
          if (status.state === 'failed') sessionStorage.removeItem('studio-export');
          setPollingId(null);
        }
      } catch (error) {
        if (alive) {
          setError(error.message);
          setPollingId(null);
        }
      }
    }
    poll();
    return () => { alive = false; clearTimeout(timer); };
  }, [pollingId]);

  async function preview() {
    setPlanning(true);
    setError('');
    try {
      const nextPlan = await requestPlan(script, aspect, resolution, style, director);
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
          ...directorFields(director), style: plan.style, narration: scene.narration,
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
      const body = new FormData();
      body.append('script', script);
      body.append('aspect', aspect);
      body.append('resolution', resolution);
      body.append('style', style);
      const {planner, model_tier} = directorFields(director);
      body.append('planner', planner);
      body.append('model_tier', model_tier);
      body.append('voice', voice);
      body.append('music', music);
      body.append('sound_effects', String(soundEffects));
      const mix = audio ? audioEdit : {...audioEdit, trim_start: 0, trim_end: null};
      body.append('audio_edit', JSON.stringify(mix));
      if (plan && !draftChanged) {
        body.append('reviewed_storyboard', JSON.stringify({
          planner: plan.planner, director_model: plan.director_model,
          scenes: plan.scenes.map((scene) => ({narration: scene.narration, visual: sceneVisual(scene)})),
        }));
      }
      if (audio) body.append('narration', audio);
      const nextJob = await api('/api/jobs', {method: 'POST', body});
      setJob(nextJob);
      sessionStorage.setItem('studio-export', nextJob.id);
      setPollingId(nextJob.id);
    } catch (error) {
      setError(error.message);
    } finally {
      setSubmitting(false);
    }
  }

  return <>
    <header className="topbar">
      <div className="brand"><span className="brand-icon" aria-hidden="true">▷</span> Local AI Video Studio</div>
      <div className="mode"><span aria-hidden="true" /> On this computer</div>
    </header>
    <main>
      <div className="heading">
        <h1>Script to video</h1>
        <p>Direct an animated explainer with narration, music, and captions.</p>
      </div>
      <div className="workspace">
        <section className="panel editor" aria-labelledby="script-heading">
          <div className="panel-title"><h2 id="script-heading">Script</h2><span className="muted">{wordCount} words</span></div>
          <textarea aria-label="Script" value={script} maxLength={maxScript} onChange={(event) => setScript(event.target.value)} spellCheck />
          <div className="settings">
            <label>Visual style
              <select value={style} onChange={(event) => setStyle(event.target.value)}>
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
              <select value={director} onChange={(event) => setDirector(event.target.value)}>
                <option value="quality" disabled={!health?.ollama.quality}>Ollama · Quality</option>
                <option value="fast" disabled={!health?.ollama.fast}>Ollama · Fast</option>
                <option value="rules">Offline rules</option>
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
          <label className="sound-setting">
            <input type="checkbox" checked={soundEffects} onChange={(event) => setSoundEffects(event.target.checked)} />
            Scene sound effects
          </label>
          <label className="upload">Use a recording <span>Optional</span>
            <input type="file" accept="audio/*,.wav,.mp3,.m4a,.flac,.ogg,.aac" onChange={(event) => setAudio(event.target.files[0] ?? null)} />
          </label>
          <p className="muted note">{audio ? 'Your recording replaces the narrator. Caption timing is estimated for recordings.' : 'Narration and music are added during export.'}</p>
          <AudioControls edit={audioEdit} setEdit={setAudioEdit} hasRecording={Boolean(audio)} music={music} effects={soundEffects} />
          <div className="actions">
            <button type="button" className="secondary" disabled={planning || revising || !wordCount} onClick={preview}>{planning ? 'Planning…' : 'Update storyboard'}</button>
            <button type="button" className="primary" disabled={!exportReady || !wordCount || busy || planning || revising || plan?.edited && draftChanged} onClick={exportVideo}>{busy ? 'Exporting…' : 'Export MP4'}</button>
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
          {plan?.director_model && <p className="muted note">Directed by {plan.director_model}</p>}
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
      {job && <section className="panel export" aria-labelledby="export-heading">
        <div className="panel-title"><h2 id="export-heading">Latest export</h2><span role="status" className={job.state === 'failed' ? 'notice' : 'muted'}>{job.message}</span></div>
        {job.scenes && <p className="muted note">{job.scenes.rendered} rendered · {job.scenes.reused} reused</p>}
        {job.files && <>
          <video key={job.id} controls preload="metadata" src={job.files['video.mp4']} />
          <div className="downloads">
            {Object.entries({'video.mp4': 'MP4', 'captions.srt': 'Captions', 'storyboard.json': 'Storyboard', 'qc.json': 'QC report', 'manifest.json': 'Asset manifest'}).map(([file, label]) =>
              <a key={file} href={job.files[file]} download={file}>{label} ↓</a>
            )}
          </div>
        </>}
      </section>}
    </main>
  </>;
}

createRoot(document.getElementById('root')).render(<Studio />);
