import React, {useEffect, useRef, useState} from 'react';
import {createRoot} from 'react-dom/client';
import {Player} from '@remotion/player';
import {Video, templateLabel} from '../renderer/Video.jsx';
import './studio.css';

const sample = 'Why does a small task feel so hard to start? When you picture the whole job at once, your brain sees effort before it sees progress. Instead, make the first move smaller. Open the document, write one line, then stop if you want. That tiny action gives you something worry never does: evidence that you can begin. Next time you feel stuck, ask yourself what you can do in two minutes.';

async function api(url, options) {
  const response = await fetch(url, options);
  const data = await response.json();
  if (!response.ok) {
    throw new Error(typeof data.detail === 'string' ? data.detail : data.detail?.[0]?.msg ?? 'The request failed.');
  }
  return data;
}

const requestPlan = (script, aspect) => api('/api/storyboard', {
  method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({script, aspect}),
});
const active = (job) => ['queued', 'running'].includes(job?.state);

function Studio() {
  const [script, setScript] = useState(sample);
  const [aspect, setAspect] = useState('16:9');
  const [audio, setAudio] = useState(null);
  const [health, setHealth] = useState(null);
  const [plan, setPlan] = useState(null);
  const [planning, setPlanning] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [job, setJob] = useState(null);
  const [pollingId, setPollingId] = useState(() => sessionStorage.getItem('studio-export'));
  const [error, setError] = useState('');
  const player = useRef(null);
  const draftChanged = plan && (plan.script !== script || plan.aspect !== aspect);
  const busy = submitting || Boolean(pollingId);
  const wordCount = script.trim().split(/\s+/).filter(Boolean).length;
  const exportReady = health?.export_ready;

  useEffect(() => {
    api('/api/health').then(setHealth).catch((error) => setError(error.message));
    setPlanning(true);
    requestPlan(sample, '16:9').then(setPlan).catch((error) => setError(error.message))
      .finally(() => setPlanning(false));
  }, []);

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
      setPlan(await requestPlan(script, aspect));
    } catch (error) {
      setError(error.message);
    } finally {
      setPlanning(false);
    }
  }

  async function exportVideo() {
    setSubmitting(true);
    setError('');
    try {
      const body = new FormData();
      body.append('script', script);
      body.append('aspect', aspect);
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
      <div className="mode"><span aria-hidden="true" /> Offline planner</div>
    </header>
    <main>
      <div className="heading">
        <h1>Script to video</h1>
        <p>Turn a finished script into an animated stickman explainer.</p>
      </div>
      <div className="workspace">
        <section className="panel editor" aria-labelledby="script-heading">
          <div className="panel-title"><h2 id="script-heading">Script</h2><span className="muted">{wordCount} words</span></div>
          <textarea aria-label="Script" value={script} maxLength={4000} onChange={(event) => setScript(event.target.value)} spellCheck />
          <div className="settings">
            <label>Format
              <select value={aspect} onChange={(event) => setAspect(event.target.value)}>
                <option value="16:9">Landscape · 16:9</option>
                <option value="9:16">Portrait · 9:16</option>
              </select>
            </label>
            <div className="style-setting"><span>Visual style</span><div>Stickman</div></div>
          </div>
          <label className="upload">Narration <span>Optional</span>
            <input type="file" accept="audio/*,.wav,.mp3,.m4a,.flac,.ogg,.aac" onChange={(event) => setAudio(event.target.files[0] ?? null)} />
          </label>
          <p className="muted note">Preview is silent. Supplied audio is mixed into the MP4 and caption timings are estimated.</p>
          <div className="actions">
            <button type="button" className="secondary" disabled={planning || !wordCount} onClick={preview}>{planning ? 'Planning…' : 'Update storyboard'}</button>
            <button type="button" className="primary" disabled={!exportReady || !wordCount || busy} onClick={exportVideo}>{busy ? 'Exporting…' : 'Export MP4'}</button>
          </div>
          {health && !exportReady && <p className="notice">Export setup required: {Object.entries(health.tools).filter(([, ready]) => !ready).map(([name]) => name).join(', ')}.</p>}
          {error && <p className="notice" role="alert">{error}</p>}
        </section>
        <section className="panel preview" aria-labelledby="preview-heading">
          <div className="panel-title">
            <h2 id="preview-heading">Storyboard preview</h2>
            {plan && <span className="muted">{(plan.duration_in_frames / plan.fps).toFixed(1)} s · {plan.aspect}</span>}
          </div>
          <div className={`preview-screen ${plan?.aspect === '9:16' ? 'vertical' : ''}`}>
            {plan ? <Player
              key={JSON.stringify([plan.script, plan.aspect])} ref={player} component={Video}
              inputProps={{plan}} durationInFrames={plan.duration_in_frames} fps={plan.fps}
              compositionWidth={plan.width} compositionHeight={plan.height} controls showVolumeControls={false}
              style={{width: '100%', aspectRatio: plan.width / plan.height}}
            /> : <p>{planning ? 'Building storyboard…' : 'Update the storyboard to preview it.'}</p>}
          </div>
          {draftChanged && <p className="muted note">Update the storyboard to preview your edits.</p>}
          {plan && <ol className="scenes" aria-label="Scenes">
            {plan.scenes.map((scene, index) => <li key={scene.id}>
              <button type="button" onClick={() => player.current?.seekTo(scene.start)} title={scene.narration}>
                <span className="scene-index">{index + 1}</span>
                <span><strong>{templateLabel(scene.template)}</strong><small>{(scene.start / plan.fps).toFixed(1)} s</small></span>
              </button>
            </li>)}
          </ol>}
        </section>
      </div>
      {job && <section className="panel export" aria-labelledby="export-heading">
        <div className="panel-title"><h2 id="export-heading">Latest export</h2><span role="status" className={job.state === 'failed' ? 'notice' : 'muted'}>{job.message}</span></div>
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
