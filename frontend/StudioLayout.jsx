import {looksLikePromptScript} from './promptScript.js';
import React from 'react';
import {captionLooks} from '../renderer/Captions.jsx';
import {sceneLabel} from '../renderer/Video.jsx';
import {AudioControls, SceneControls} from './ProductionControls.jsx';
import {PromptLibrary} from './PromptLibrary.jsx';
import {DeleteButton, NameForm, renderDetails} from './Projects.jsx';
import {activeJob, api, jsonRequest, libraryUrl} from './api.js';

const tabs = ['Script', 'Visuals', 'Captions', 'Audio', 'Exports'];
const renderFiles = {'video.mp4': 'MP4', 'captions.srt': 'Captions', 'storyboard.json': 'Storyboard',
  'qc.json': 'QC report', 'manifest.json': 'Asset manifest', 'settings.json': 'Render settings'};

export function StudioLayout({ identity, inputs, picture, sound, timeline, delivery, tasks, previewPlayer }) {
  const {project, video, videoName, setVideoName, endpoint, health, managing, leaving, uploading, saving, saveError,
    dirty, error, manageError} = identity;
  const {tab, setTab, source, setSource, brief, setBrief, inputMode, setInputMode, briefSeconds, setBriefSeconds,
    script, setScript, sample, director, setDirector, ai, chosenProvider, legacyDirector, wordCount, promptNote, applyPrompt} = inputs;
  const {style, changeStyle, aspect, setAspect, resolution, setResolution, promptPreset, applyPreset, clearPreset,
    captionLook, setCaptionLook, images, uploadingImage, findingStock, stockNote, documentary, setDocumentary,
    direction, setDirection, directionCards, generator, generating, generateNote, imagePrompt, setImagePrompt} = picture;
  const {audio, voice, setVoice, music, setMusic, soundEffects, setSoundEffects, audioEdit, setAudioEdit} = sound;
  const {plan, selected, draftChanged, planning, revising, selectedScene, viewPlan} = timeline;
  const {renderId, setRenderId, displayedJob, renderName, renders, busy, exportReady} = delivery;
  const exportedVideo = source === 'export' ? displayedJob?.files?.['video.mp4'] : null;
  const previewAspect = exportedVideo && displayedJob.width && displayedJob.height
    ? (displayedJob.height > displayedJob.width ? '9:16' : '16:9') : aspect;
  const previewDuration = exportedVideo ? displayedJob.duration_seconds : plan && plan.duration_in_frames / plan.fps;
  const {save, leaveEditor, manageItem, deleteVideo, exportVideo, preview, writeFromBrief, writing, attachImage, findStock, generateMissing, generateSelected,
    attachRecording, uploadRecording, selectScene, updateScene, regenerate, renameRender, deleteRender, showError} = tasks;
  const promptScript = looksLikePromptScript(script);
  const cardChoice = !direction ? '' : direction === 'auto' || directionCards.some((card) => card.id === direction) ? direction : 'custom';
  const changeTab = (name) => {
    setTab(name);
    if (name === 'Visuals' || name === 'Captions') setSource('preview');
  };

  return <main className="studio-shell">
    <header className="studio-heading">
      <button type="button" className="studio-back" aria-label="Back to projects" disabled={uploading || leaving}
        onClick={() => leaveEditor(libraryUrl(project.id))}>← Projects</button>
      <div className="studio-title"><span>{project.name}</span><h1>{videoName}</h1></div>
      <span className="muted studio-save" role="status">{saving ? 'Saving draft…' : saveError ? 'Draft needs attention' : dirty ? 'Unsaved draft' : 'Draft saved'}</span>
      <button type="button" className="secondary studio-setting" disabled={uploading || leaving}
        onClick={() => leaveEditor(`/?settings=ai&project=${project.id}&video=${video.id}`)}>AI settings</button>
      <details className="studio-menu" inert={leaving}>
        <summary>Edit video</summary>
        <div className="studio-menu-body">
          <NameForm key={videoName} label="New video name" action="Save video name" initial={videoName} busy={managing}
            submit={(name) => manageItem(async () => setVideoName((await api(endpoint, jsonRequest('PATCH', {name}))).name))} />
          <div className="actions">
            <button type="button" className="secondary" onClick={() => api(`${endpoint}/open-folder`, {method: 'POST'}).catch(showError)}>Open video folder</button>
            <DeleteButton disabled={managing || busy || uploading} message={`Move “${videoName}” and its renders to Trash?`} onDelete={deleteVideo}>Delete video</DeleteButton>
          </div>
          {manageError?.area === 'video' && <p className="notice" role="alert">{manageError.message}</p>}
        </div>
      </details>
    </header>
    <div className="studio-workspace" inert={leaving}>
      <section className="studio-inspector panel" aria-label="Video controls">
        <div className="studio-tabs" role="tablist" aria-label="Editor tabs">
          {tabs.map((name, index) => <button key={name} type="button" role="tab" aria-selected={tab === name}
            id={`tab-${name}`} aria-controls={`panel-${name}`} tabIndex={tab === name ? 0 : -1}
            onClick={() => changeTab(name)} onKeyDown={(event) => {
              const next = {ArrowRight: (index + 1) % tabs.length, ArrowLeft: (index + tabs.length - 1) % tabs.length,
                Home: 0, End: tabs.length - 1}[event.key];
              if (next === undefined) return;
              event.preventDefault();
              changeTab(tabs[next]);
              document.getElementById(`tab-${tabs[next]}`)?.focus();
            }}>{name}</button>)}
        </div>
        <div className="studio-panel-content">
          <section role="tabpanel" aria-labelledby="tab-Script" id="panel-Script" hidden={tab !== 'Script'}>
            <div className="studio-switch"><button type="button" aria-pressed={inputMode === 'script'} disabled={writing} onClick={() => setInputMode('script')}>Exact script</button>
              <button type="button" aria-pressed={inputMode === 'brief'} disabled={writing} onClick={() => setInputMode('brief')}>Creative brief</button></div>
            {inputMode === 'brief' ? <>
              <label>Creative brief<textarea value={brief} maxLength={8000} disabled={writing} placeholder="Describe the topic, audience, tone, and the type of video you want."
                onChange={(event) => setBrief(event.target.value)} /></label>
              <label className="studio-duration">Approximate length<select value={briefSeconds} disabled={writing} onChange={(event) => setBriefSeconds(Number(event.target.value))}>
                {[15, 30, 45, 60, 90, 120].map((seconds) => <option key={seconds} value={seconds}>{seconds} seconds</option>)}
              </select></label>
              <div className="actions"><button type="button" className="primary" disabled={writing || brief.trim().length < 5 || director === 'rules'}
                onClick={writeFromBrief}>{writing ? 'Writing…' : 'Generate script'}</button></div>
              {script.trim() && <p className="muted note">Generating a new script replaces the current narration.</p>}
              {director === 'rules' && <p className="muted note">Select a working AI director to write from a brief.</p>}
            </> : <>
              <div className="panel-title"><h2>{promptScript ? 'Production prompt' : 'Narration'}</h2>
                {!promptScript && <span className="muted">{wordCount} words</span>}</div>
              <textarea aria-label="Script" value={script} maxLength={40000}
                placeholder="Paste narration, or a full production prompt with scene headings, spoken lines, and visual and audio directions."
                onChange={(event) => setScript(event.target.value)} spellCheck />
              {promptScript && <div className="actions"><button type="button" className="secondary" disabled={planning} onClick={applyPrompt}>
                Apply prompt script</button><span className="muted note">Update storyboard and Export MP4 apply it automatically.</span></div>}
              {promptNote && <p className="muted note" role="status">{promptNote}</p>}
              {!script && <div className="actions"><button type="button" className="secondary" onClick={() => setScript(sample)}>Use sample script</button></div>}
            </>}
            <label className="studio-director">Director<select aria-label="Director" value={director} disabled={writing} onChange={(event) => setDirector(event.target.value)}>
              <option value="auto">Auto · best available AI</option>
              <option value="auto-private">Auto · private (this laptop only)</option>
              <option value="rules">Offline rules</option>
              {ai.providers.filter((item) => item.enabled || item.id === director).map((item) =>
                <option key={item.id} value={item.id} disabled={!item.enabled}>{item.name}{item.scope === 'hosted' ? ' · Hosted' : ' · Local'}</option>)}
              {legacyDirector && <option value={director} disabled={!health?.ollama[director]}>Ollama · {director === 'fast' ? 'Fast' : 'Quality'}</option>}
              {!['rules', 'auto', 'auto-private'].includes(director) && !legacyDirector && !chosenProvider && <option value={director} disabled>Unavailable provider</option>}
            </select></label>
            {director === 'auto' && <p className="muted note">Auto picks the best working AI for each task (Gemini, Groq, FreeLLMAPI or local Ollama) and falls back to offline rules. Scripts may be sent to the cloud provider it picks.</p>}
            {director === 'auto-private' && <p className="muted note">Auto uses only AI running on this laptop. Nothing is sent to the cloud.</p>}
            {chosenProvider?.scope === 'hosted' && <p className="muted note">AI requests send the current brief or script to {chosenProvider.name}.</p>}
          </section>
          <section role="tabpanel" aria-labelledby="tab-Visuals" id="panel-Visuals" hidden={tab !== 'Visuals'}>
            <div className="settings studio-form-grid">
              <label>Visual style<select value={style} onChange={(event) => changeStyle(event.target.value)}>
                <option value="cinematic">Cinematic</option><option value="motion_graphics">Motion Graphics</option>
                <option value="whiteboard">Whiteboard</option><option value="kinetic_typography">Kinetic Typography</option>
                <option value="stickman">Stickman</option>
              </select></label>
              <label>Format<select value={aspect} onChange={(event) => setAspect(event.target.value)}>
                <option value="16:9">Landscape · 16:9</option><option value="9:16">Portrait · 9:16</option>
              </select></label>
              <label>Resolution<select value={resolution} onChange={(event) => setResolution(event.target.value)}>
                <option value="720p">720p</option><option value="1080p">1080p</option>
              </select></label>
            </div>
            {plan && <SceneControls plan={plan} selected={selected} selectScene={selectScene} updateScene={updateScene}
              regenerate={regenerate} blocked={Boolean(draftChanged) || planning || revising} revising={revising} />}
            {plan && !draftChanged && <section className="production-settings" aria-label="Stock stills">
              <button type="button" className="secondary" disabled={findingStock || planning || revising} onClick={findStock}>
                {findingStock ? 'Finding stock images…' : 'Find stock images for all scenes'}</button>
              <label className="check"><input type="checkbox" checked={documentary} onChange={(event) => setDocumentary(event.target.checked)} />
                Include documentary sources: Smithsonian, Openverse and Wikimedia (history, museums, places; review results)</label>
              {stockNote && <p className="muted note" role="status">{stockNote}</p>}
              {(generator?.cloudflare || generator?.local) && <button type="button" className="secondary"
                disabled={generating || findingStock || planning || revising} onClick={generateMissing}>
                {generating ? 'Generating…' : 'Generate AI images for scenes without a still'}</button>}
              {generator && !generator.cloudflare && !generator.local && <p className="muted note">
                AI image generation is not set up. See docs/PERSONAL_LAPTOP_SETUP.md.</p>}
              {generateNote && <p className="muted note" role="status">{generateNote}</p>}
            </section>}
            {selectedScene && !draftChanged && <section className="production-settings" aria-label="Scene still">
              <label>Scene image<select value={selectedScene.image_id ?? ''} disabled={uploadingImage}
                onChange={(event) => updateScene(selectedScene.id, {image_id: event.target.value || null})}>
                <option value="">Use scene artwork</option>{images.map((image) => <option key={image.id} value={image.id}>{image.name}</option>)}
              </select></label>
              {(generator?.cloudflare || generator?.local) && <>
                <label>AI image prompt<textarea aria-label="AI image prompt" maxLength={400} value={imagePrompt}
                  onChange={(event) => setImagePrompt(event.target.value)} /></label>
                <button type="button" className="secondary" disabled={generating || imagePrompt.trim().length < 3}
                  onClick={generateSelected}>{generating ? 'Generating…' : `Generate AI image (${
                    director === 'auto-private' || !generator.cloudflare ? 'local' : 'Cloudflare'})`}</button>
              </>}
              <label className="upload">Upload a scene still<input type="file" accept="image/png,image/jpeg" disabled={uploadingImage} onChange={attachImage} /></label>
            </section>}
            <section className="production-settings" aria-label="Creative direction">
              <label>Creative direction<select value={cardChoice} onChange={(event) => setDirection(event.target.value === 'custom' ? ' ' : event.target.value)}>
                <option value="">None</option>
                <option value="auto">Auto · best match for this script</option>
                {directionCards.map((card) => <option key={card.id} value={card.id}>{card.title} · {card.use_for.slice(0, 3).join(', ')}</option>)}
                <option value="custom">My own direction…</option>
              </select></label>
              {cardChoice === 'custom' && <textarea aria-label="Your direction" maxLength={1200} value={direction.trimStart()}
                placeholder="e.g. dark, slow and tense; fog and night shots; minimal text; no gore"
                onChange={(event) => setDirection(event.target.value || ' ')} />}
              {cardChoice && cardChoice !== 'custom' && cardChoice !== 'auto' &&
                <p className="muted note">{directionCards.find((card) => card.id === cardChoice)?.guidance}</p>}
              <p className="muted note">Direction guides the AI director the next time you update the storyboard.</p>
            </section>
            <PromptLibrary selected={promptPreset} onApply={applyPreset} onClear={clearPreset} />
          </section>
          <section role="tabpanel" aria-labelledby="tab-Captions" id="panel-Captions" hidden={tab !== 'Captions'}>
            <h2>Caption style</h2>
            <div className="caption-cards" role="group" aria-label="Caption style">
              {Object.entries(captionLooks).map(([look, label]) => <button key={look} type="button" aria-pressed={captionLook === look}
                aria-label={label} onClick={() => setCaptionLook(look)}>
                <span data-look={look} aria-hidden="true">{look === 'off' ? '—' : look === 'one_word' ? <strong>Together</strong> : <>Make <strong>it</strong> clear</>}</span>
                {label}
              </button>)}
            </div>
            {style === 'kinetic_typography' ? <p className="muted note">Kinetic Typography uses the spoken text as the scene artwork.</p> :
              <p className="muted note">Generated narration highlights words when the speech engine provides matching timings. The storyboard preview uses phrase timing.</p>}
          </section>
          <section role="tabpanel" aria-labelledby="tab-Audio" id="panel-Audio" hidden={tab !== 'Audio'}>
            <div className="settings studio-form-grid">
              <label>Narrator<select value={voice} onChange={(event) => setVoice(event.target.value)} disabled={Boolean(audio)}>
                <option value="windows" disabled={!health?.voices.windows}>Windows voice</option>
                <option value="kokoro" disabled={!health?.voices.kokoro}>Heart · US English</option>
                <option value="kokoro_michael" disabled={!health?.voices.kokoro_michael}>Michael · US English</option>
                <option value="kokoro_emma" disabled={!health?.voices.kokoro_emma}>Emma · UK English</option>
                <option value="none">Silent</option>
              </select></label>
              <label>Background music<select value={music} onChange={(event) => setMusic(event.target.value)}>
                <option value="none">None</option><option value="calm">Calm</option><option value="upbeat">Upbeat</option><option value="wonder">Wonder</option>
                <option value="piano">Gentle piano</option>
              </select></label>
            </div>
            <label className="sound-setting"><input type="checkbox" checked={soundEffects} onChange={(event) => setSoundEffects(event.target.checked)} />Scene sound effects</label>
            <label className="upload">Use a recording<input type="file" accept="audio/*,.wav,.mp3,.m4a,.flac,.ogg,.aac" disabled={uploading} onChange={uploadRecording} /></label>
            {uploading && <p className="muted note" role="status">Saving recording…</p>}
            {audio && <><div className="actions recording-actions"><span>{audio.name}</span>
              <button type="button" className="secondary" disabled={uploading} onClick={() => attachRecording(null)}>Remove recording</button></div>
              <p className="muted note">Captions use estimated timing for uploaded recordings.</p></>}
            <AudioControls edit={audioEdit} setEdit={setAudioEdit} hasRecording={Boolean(audio)} music={music} effects={soundEffects} />
          </section>
          <section role="tabpanel" aria-labelledby="tab-Exports" id="panel-Exports" hidden={tab !== 'Exports'}>
            <h2 id="export-heading">Render history</h2>
            {renders.length > 0 ? <>
              <label className="render-picker">Export revision<select value={renderId} onChange={(event) => {
                setRenderId(event.target.value); setSource('export');
              }}>
                {renders.map((item, index) => <option key={item.id} value={item.id}>{item.name ?? `Render ${renders.length - index}`} · {item.state === 'complete' ? renderDetails(item) || 'Ready' : item.state}</option>)}
              </select></label>
              <p role="status" className={displayedJob?.state === 'failed' ? 'notice' : 'muted'}>{displayedJob?.message}</p>
              {displayedJob?.scenes && <p className="muted note">{displayedJob.scenes.rendered} rendered · {displayedJob.scenes.reused} reused</p>}
              {displayedJob && <>
                <div className="downloads">
                  {Object.entries(renderFiles).filter(([file]) => displayedJob.files?.[file]).map(([file, label]) =>
                    <a key={file} href={displayedJob.files[file]} download={file}>{label}</a>)}
                </div>
                <div className="actions"><button type="button" className="secondary" onClick={() => api(`${endpoint}/renders/${displayedJob.id}/open-folder`,
                  {method: 'POST'}).catch(showError)}>Open render folder</button></div>
                <details className="project-renaming" key={displayedJob.id}>
                  <summary>Edit render</summary><NameForm key={renderName} label="New render name" action="Save render name" initial={renderName}
                    busy={managing || activeJob(displayedJob)} submit={renameRender} />
                  <div className="actions"><DeleteButton disabled={managing || activeJob(displayedJob)}
                    message={`Move “${renderName}” and its export files to Trash?`} onDelete={deleteRender}>Delete render</DeleteButton></div>
                </details>
                {manageError?.area === 'render' && <p className="notice" role="alert">{manageError.message}</p>}
              </>}
            </> : <p className="muted note">Exports from this video will appear here.</p>}
          </section>
        </div>
        <div className="studio-actionbar">
          {saveError && <p className="notice" role="alert">{saveError.message} {saveError.status !== 409 &&
            <button type="button" onClick={() => save().catch(() => {})}>Retry save</button>}</p>}
          {error && <p className="notice" role="alert">{error}</p>}
          {health && !exportReady && <p className="notice">Export needs {Object.entries(health.tools).filter(([, ready]) => !ready).map(([name]) => name).join(', ')}.</p>}
          <div className="actions">
            <button type="button" className="secondary" disabled={planning || writing || revising || !wordCount} onClick={preview}>{planning ? 'Planning…' : 'Update storyboard'}</button>
            <button type="button" className="primary" disabled={!exportReady || !wordCount || busy || planning || revising || writing || uploading || uploadingImage || managing || plan?.edited && draftChanged}
              onClick={exportVideo}>{busy ? 'Exporting…' : 'Export MP4'}</button>
          </div>
        </div>
      </section>
      <section className="studio-preview panel" aria-labelledby="preview-heading">
        <div className="studio-preview-header">
          <h2 id="preview-heading">Preview</h2>
          <div className="studio-switch"><button type="button" aria-pressed={source === 'preview'} onClick={() => setSource('preview')}>Storyboard</button>
            <button type="button" aria-pressed={source === 'export'} disabled={!renders.length} onClick={() => {setTab('Exports'); setSource('export');}}>Export</button></div>
          <span className="muted">{previewDuration != null ? `${previewDuration.toFixed(1)} s · ` : ''}{previewAspect}</span>
        </div>
        <div className={`studio-screen ${previewAspect === '9:16' ? 'vertical' : ''}`}>
          {exportedVideo ? <video key={displayedJob.id} controls preload="metadata" aria-label="Exported video" src={exportedVideo} /> :
            viewPlan ? previewPlayer : <p className="muted">{planning ? 'Building storyboard…' : 'Update the storyboard to see your video.'}</p>}
        </div>
        {source === 'preview' && plan && <ol className="scenes studio-timeline" aria-label="Scenes">
          {plan.scenes.map((scene, index) => <li key={scene.id}><button type="button" onClick={() => selectScene(scene.id)}
            title={scene.narration} aria-pressed={scene.id === selected}><span className="scene-index">{index + 1}</span>
            <span><strong>{sceneLabel(scene, plan.style)}</strong><small>{(scene.start / plan.fps).toFixed(1)} s</small></span></button></li>)}
        </ol>}
        {plan?.director_model && <p className="muted note">Directed by {plan.director_provider ? `${plan.director_provider.name} · ` : ''}{plan.director_model}</p>}
        {plan?.planner_note && <p className="muted note" role="status">{plan.planner_note}</p>}
        {draftChanged && <p className="muted note">Update the storyboard to preview your edits.</p>}
      </section>
    </div>
  </main>;
}
