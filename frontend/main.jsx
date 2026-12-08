import React, {useEffect, useImperativeHandle, useRef, useState} from 'react';
import {createRoot} from 'react-dom/client';
import {Video} from '../renderer/Video.jsx';
import {initialAudioEdit, sceneVisual} from './ProductionControls.jsx';
import {activeJob, api, jsonRequest, libraryUrl, videoApi} from './api.js';
import {Projects} from './Projects.jsx';
import {looksLikePromptScript} from './promptScript.js';
import {useDraft} from './useDraft.js';
import {AISettings} from './AISettings.jsx';
import {StudioLayout} from './StudioLayout.jsx';
import './studio.css';

const sample = 'Why is it so hard to start? When your brain expects discomfort, it reaches for a quick reward. You scroll on your phone. Instead of tackling the whole checklist, set a timer. Then climb one small step at a time.';

function directorFields(director) {
  if (director === 'rules') return {planner: 'rules'};
  if (director === 'auto' || director === 'auto-private') return {planner: 'auto', private: director === 'auto-private'};
  if (director === 'fast' || director === 'quality') return {planner: 'ollama', model_tier: director};
  return {planner: 'provider', provider_id: director};
}
const requestPlan = (script, aspect, resolution, style, director, preset, captionLook, extra = {}) => api('/api/storyboard',
  jsonRequest('POST', {script, aspect, resolution, style, prompt_preset: preset, caption_look: captionLook, ...directorFields(director),
    ...(extra.directives ? {directives: extra.directives} : {}), ...(extra.direction ? {direction: extra.direction} : {})}));
const maxScript = 16000;

function PreviewPlayer({plan, ref, imageUrl}) {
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
    <div className="stage-frame"><Video plan={plan} frame={frame} imageUrl={imageUrl} /></div>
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
  const [tab, setTab] = useState(initialRender ? 'Exports' : 'Script');
  const [source, setSource] = useState(initialRender ? 'export' : 'preview');
  const [brief, setBrief] = useState(saved.brief ?? '');
  const [inputMode, setInputMode] = useState(saved.brief && !saved.script ? 'brief' : 'script');
  const [briefSeconds, setBriefSeconds] = useState(45);
  const [writing, setWriting] = useState(false);
  const [captionLook, setCaptionLook] = useState(saved.captionLook ?? 'clean');
  const [images, setImages] = useState([]);
  const [uploadingImage, setUploadingImage] = useState(false);
  const [findingStock, setFindingStock] = useState(false);
  const [directives, setDirectives] = useState(saved.directives ?? null);
  const [directiveScript, setDirectiveScript] = useState(saved.directiveScript ?? null);
  const [direction, setDirection] = useState(saved.direction ?? '');
  const [directionCards, setDirectionCards] = useState([]);
  const [promptNote, setPromptNote] = useState('');
  const [generator, setGenerator] = useState(null);
  const [generating, setGenerating] = useState(false);
  const [generateNote, setGenerateNote] = useState('');
  const [imagePrompt, setImagePrompt] = useState('');
  const [stockNote, setStockNote] = useState('');
  const [documentary, setDocumentary] = useState(false);
  const [managing, setManaging] = useState(false);
  const [manageError, setManageError] = useState(null);
  const [script, setScript] = useState(saved.script);
  const [aspect, setAspect] = useState(saved.aspect ?? '16:9');
  const [resolution, setResolution] = useState(saved.resolution ?? '720p');
  const [style, setStyle] = useState(saved.style ?? 'stickman');
  const [promptPreset, setPromptPreset] = useState(saved.promptPreset ?? null);
  const [director, setDirector] = useState(saved.director ?? 'auto');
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
  const viewPlan = plan && {...plan, aspect, caption_look: captionLook,
    width: aspect === '9:16' ? short : long, height: aspect === '9:16' ? long : short};
  const busy = submitting || renders.some(activeJob);
  const wordCount = script.trim().split(/\s+/).filter(Boolean).length;
  const exportReady = health?.export_ready;
  const chosenProvider = ai.providers.find(({id}) => id === director);
  const legacyDirector = director === 'fast' || director === 'quality';
  const {save, saveError, saving, dirty} = useDraft(`${endpoint}/draft`, revision, saved,
    {script, brief, aspect, resolution, style, captionLook, promptPreset, director, voice, music, soundEffects, audioEdit, plan, recording: audio,
      directives, directiveScript, direction: direction || null}, uploading);

  useEffect(() => {
    api('/api/health').then((status) => {
      setHealth(status);
      if (saved.voice == null) {
        setVoice(status.voices.kokoro ? 'kokoro' : status.voices.windows ? 'windows' : 'none');
      }
      if (!saved.plan && saved.script.trim()) return requestPlan(saved.script, aspect, resolution, style, 'rules', promptPreset, captionLook);
    }).then((nextPlan) => {
      if (nextPlan) {
        setPlan({...nextPlan, previewDirector: 'rules'});
        setSelected(nextPlan.scenes[0]?.id);
      }
    }).catch((error) => setError(error.message)).finally(() => setPlanning(false));
  }, []);

  useEffect(() => {
    api(`${endpoint}/images`).then(setImages).catch((failure) => setError(failure.message));
  }, [endpoint]);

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

  useEffect(() => {
    api('/api/directions').then((result) => setDirectionCards(result.cards)).catch(() => setDirectionCards([]));
    api('/api/generate/status').then(setGenerator).catch(() => setGenerator(null));
  }, []);

  const sceneSubject = (scene) => {
    const index = plan?.scenes.findIndex(({id}) => id === scene.id) ?? -1;
    const hint = script === directiveScript && index >= 0 ? directives?.[index]?.visual : '';
    return hint || scene.queries?.[0] || scene.narration;
  };

  useEffect(() => {
    const scene = plan?.scenes.find(({id}) => id === selected);
    setImagePrompt(scene ? sceneSubject(scene) : '');
  }, [selected, plan?.scenes.length]);

  async function generateFor(scenes, subjectFor) {
    setGenerating(true);
    setError('');
    let made = 0;
    const problems = [];
    const mood = direction && direction !== 'auto' && !directionCards.some((card) => card.id === direction) ? direction.trim() : '';
    try {
      for (const [index, scene] of scenes.entries()) {
        setGenerateNote(`Generating image ${index + 1} of ${scenes.length}… (local generation can take several minutes)`);
        try {
          const image = await api(`${endpoint}/generate`, jsonRequest('POST', {
            subject: subjectFor(scene).slice(0, 400), aspect, style, mood: mood.slice(0, 120),
            private: director === 'auto-private',
          }));
          setImages((items) => [...items.filter((item) => item.id !== image.id), image]);
          updateScene(scene.id, {image_id: image.id});
          made += 1;
        } catch (failure) {
          problems.push(failure.message);
          if (/No image generator|SD_CPP_EXE|allowance|rejected|Private mode/.test(failure.message)) break;
        }
      }
      setGenerateNote(`Generated ${made} AI image${made === 1 ? '' : 's'}.` + (problems.length ? ` ${problems[0]}` : ''));
    } finally {
      setGenerating(false);
    }
  }

  async function applyPromptScript() {
    const result = await api('/api/prompt-script', jsonRequest('POST', {text: script}));
    if (!result.script.trim()) throw new Error('The prompt script has no NARRATION to speak.');
    const settings = result.settings;
    const applied = {
      script: result.script, style: settings.style ?? style, aspect: settings.aspect ?? aspect,
      resolution: settings.resolution ?? resolution, captionLook: settings.caption_look ?? captionLook,
      directives: result.directives, direction: settings.direction_value ?? direction,
    };
    setScript(applied.script);
    if (settings.style && settings.style !== style) {
      setStyle(settings.style);
      setPromptPreset(null);
    }
    setAspect(applied.aspect);
    setResolution(applied.resolution);
    setCaptionLook(applied.captionLook);
    if (settings.voice && (settings.voice === 'none' || health?.voices?.[settings.voice])) setVoice(settings.voice);
    if (settings.music) setMusic(settings.music);
    setDirectives(result.directives);
    setDirectiveScript(result.directives ? applied.script : null);
    setDirection(applied.direction ?? '');
    const changed = ['style', 'aspect', 'resolution', 'caption_look', 'voice', 'music'].filter((key) => settings[key]);
    setPromptNote(`Prompt script applied: ${result.scene_count} scene${result.scene_count === 1 ? '' : 's'}` +
      (changed.length ? `, set ${changed.join(', ').replace('caption_look', 'captions')}` : '') +
      (settings.length_seconds ? `, target length ${settings.length_seconds}s` : '') + '.' +
      (result.warnings.length ? ` ${result.warnings.join(' ')}` : ''));
    return applied;
  }

  async function preview() {
    setPlanning(true);
    setError('');
    try {
      let request = {script, style, aspect, resolution, captionLook,
        directives: script === directiveScript ? directives : null, direction};
      if (looksLikePromptScript(script)) request = await applyPromptScript();
      const nextPlan = await requestPlan(request.script, request.aspect, request.resolution, request.style, director,
        request.style === style ? promptPreset : null, request.captionLook, request);
      setPlan({...nextPlan, previewDirector: director});
      setSource('preview');
      setSelected(nextPlan.scenes[0]?.id);
      player.current?.seekTo(0);
    } catch (error) {
      setError(error.message);
    } finally {
      setPlanning(false);
    }
  }

  async function writeFromBrief() {
    setWriting(true);
    setError('');
    try {
      const draft = await api('/api/brief', jsonRequest('POST', {brief: brief.trim(), seconds: briefSeconds, ...directorFields(director)}));
      setScript(draft.script);
      setStyle(draft.style);
      setPromptPreset(null);
      setInputMode('script');
    } catch (failure) {
      setError(failure.message);
    } finally {
      setWriting(false);
    }
  }

  async function attachImage(event) {
    const file = event.target.files[0];
    event.target.value = '';
    if (!file || !selected) return;
    setUploadingImage(true);
    setError('');
    try {
      const body = new FormData();
      body.append('image', file);
      const image = await api(`${endpoint}/images`, {method: 'POST', body});
      setImages((items) => [...items.filter((item) => item.id !== image.id), image]);
      updateScene(selected, {image_id: image.id});
    } catch (failure) {
      setError(failure.message);
    } finally {
      setUploadingImage(false);
    }
  }

  async function findStock() {
    const targets = plan.scenes.filter((scene) => !scene.image_id && scene.queries?.length);
    if (!targets.length) {
      setStockNote('Every scene already has a still, or no scene has search phrases.');
      return;
    }
    setFindingStock(true);
    setError('');
    setStockNote('');
    try {
      const result = await api(`${endpoint}/stock/fill`, jsonRequest('POST', {
        scenes: targets.map(({id, queries}) => ({id, queries})), aspect, include_wikimedia: documentary,
      }));
      const byScene = new Map(result.assignments.map((item) => [item.scene_id, item.image]));
      setImages((items) => [...items.filter((item) => !result.assignments.some((a) => a.image.id === item.id)),
        ...result.assignments.map((item) => item.image)]);
      setPlan((current) => ({...current, edited: result.assignments.length > 0 || current.edited,
        scenes: current.scenes.map((scene) => byScene.has(scene.id) ? {...scene, image_id: byScene.get(scene.id).id} : scene)}));
      const missed = targets.length - result.assignments.length;
      const problems = Object.entries(result.errors).map(([name, reason]) => `${name}: ${reason}`).join('; ');
      setStockNote(`Added ${result.assignments.length} stock still${result.assignments.length === 1 ? '' : 's'}.` +
        (missed ? ` ${missed} scene${missed === 1 ? '' : 's'} kept artwork.` : '') + (problems ? ` Skipped ${problems}.` : ''));
    } catch (failure) {
      setError(failure.message);
    } finally {
      setFindingStock(false);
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
      body.append('caption_look', captionLook);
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
          scenes: plan.scenes.map((scene) => ({narration: scene.narration, visual: sceneVisual(scene), image_id: scene.image_id ?? null})),
        }));
      }
      if (audio) body.append('recording_id', audio.id);
      const nextJob = await api('/api/jobs', {method: 'POST', body});
      setRenders((items) => [nextJob, ...items]);
      setJob(nextJob);
      setRenderId(nextJob.id);
      setTab('Exports');
      setSource('export');
    } catch (error) {
      setError(error.message);
    } finally {
      setSubmitting(false);
    }
  }

  const displayedJob = job?.id === renderId ? job : null;
  const renderName = displayedJob?.name ?? `Render ${renders.length - renders.findIndex(({id}) => id === renderId)}`;
  const selectedScene = plan?.scenes.find((scene) => scene.id === selected);
  const renameRender = (name) => manageItem(async () => {
    const id = displayedJob.id;
    const updated = await api(`${endpoint}/renders/${id}`, jsonRequest('PATCH', {name}));
    setRenders((items) => items.map((item) => item.id === id ? {...item, ...updated} : item));
    setJob((current) => current?.id === id ? {...current, ...updated} : current);
  }, 'render');

  const deleteRender = () => manageItem(async () => {
    const id = displayedJob.id;
    await api(`${endpoint}/renders/${id}`, {method: 'DELETE'});
    setRenders((items) => items.filter((item) => item.id !== id));
    setRenderId((current) => current === id ? renders.find((item) => item.id !== id)?.id : current);
    setJob((current) => current?.id === id ? null : current);
  }, 'render');

  return <StudioLayout
    identity={{project, video, videoName, setVideoName, endpoint, health, managing, leaving, uploading, saving, saveError,
      dirty, error, manageError}}
    inputs={{tab, setTab, source, setSource, brief, setBrief, inputMode, setInputMode, briefSeconds, setBriefSeconds,
      script, setScript, sample, maxScript, director, setDirector, ai, chosenProvider, legacyDirector, wordCount, promptNote,
      applyPrompt: () => applyPromptScript().catch((failure) => setError(failure.message))}}
    picture={{style, changeStyle: (value) => {setStyle(value); setPromptPreset(null);}, aspect, setAspect, resolution,
      setResolution, promptPreset, applyPreset: (preset) => {setStyle(preset.style); setPromptPreset(preset.id);},
      clearPreset: () => setPromptPreset(null), captionLook, setCaptionLook, images, uploadingImage, findingStock, stockNote, documentary, setDocumentary,
      direction, setDirection, directionCards, generator, generating, generateNote, imagePrompt, setImagePrompt}}
    sound={{audio, voice, setVoice, music, setMusic, soundEffects, setSoundEffects, audioEdit, setAudioEdit}}
    timeline={{plan, selected, draftChanged, planning, revising, selectedScene, viewPlan}}
    delivery={{renderId, setRenderId, displayedJob, renderName, renders, busy, exportReady}}
    tasks={{save, leaveEditor, manageItem, deleteVideo, exportVideo, preview, writeFromBrief, writing, attachImage, findStock,
      generateMissing: () => generateFor(plan.scenes.filter((scene) => !scene.image_id), sceneSubject),
      generateSelected: () => generateFor(plan.scenes.filter((scene) => scene.id === selected), () => imagePrompt),
      attachRecording, uploadRecording, selectScene, updateScene, regenerate, renameRender, deleteRender, showError: setError}}
    previewPlayer={viewPlan && <PreviewPlayer key={JSON.stringify([plan.script, plan.style, plan.director_model])}
      ref={player} plan={viewPlan} imageUrl={(id) => `${endpoint}/images/${id}`} />}
  />;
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
