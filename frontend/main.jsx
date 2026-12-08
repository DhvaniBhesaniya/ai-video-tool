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

function PreviewPlayer({plan, ref, imageUrl, prepareAudio, canPlayAudio, showError}) {
  const [frame, setFrame] = useState(0);
  const [playing, setPlaying] = useState(false);
  const [preparing, setPreparing] = useState(false);
  const [audioPlan, setAudioPlan] = useState(null);
  const media = useRef(null);
  const mounted = useRef(false);
  const position = useRef(0);
  const visiblePlan = audioPlan ?? plan;
  const last = visiblePlan.duration_in_frames - 1;

  function seek(next) {
    position.current = next;
    setFrame(next);
  }

  useImperativeHandle(ref, () => ({
    seekTo(next, sceneId) {
      if (media.current) media.current.pause();
      setPlaying(false);
      const destination = audioPlan?.scenes.find((scene) => scene.id === sceneId)?.start ?? next;
      if (media.current && audioPlan) media.current.currentTime = destination / audioPlan.fps;
      seek(destination);
    },
  }), [audioPlan]);
  useEffect(() => {
    mounted.current = true;
    return () => {
      mounted.current = false;
      if (media.current) {
        media.current.pause();
        media.current.removeAttribute('src');
      }
    };
  }, []);
  useEffect(() => {
    if (!playing) return;
    const beginning = performance.now();
    const initial = position.current === last ? 0 : position.current;
    const timer = setInterval(() => {
      const clock = audioPlan ? media.current.currentTime : (performance.now() - beginning) / 1000;
      const next = Math.min(last, (audioPlan ? 0 : initial) + Math.floor(clock * visiblePlan.fps));
      seek(next);
      if (audioPlan ? media.current.ended : next === last) setPlaying(false);
    }, 1000 / visiblePlan.fps);
    return () => clearInterval(timer);
  }, [playing, last, visiblePlan.fps, audioPlan]);

  async function playAudio() {
    setPlaying(false);
    setPreparing(true);
    try {
      if (!media.current) {
        const result = await prepareAudio();
        if (!mounted.current) return;
        media.current = new Audio('data:audio/mpeg;base64,' + result.audio);
        setAudioPlan(result.plan);
      }
      if (media.current.ended) media.current.currentTime = 0;
      await media.current.play();
      if (mounted.current) setPlaying(true);
    } catch (error) {
      if (mounted.current) showError(error.message);
    } finally {
      if (mounted.current) setPreparing(false);
    }
  }

  function toggleAnimation() {
    if (playing) {
      media.current?.pause();
      setPlaying(false);
    } else if (audioPlan) {
      playAudio();
    } else {
      setPlaying(true);
    }
  }

  return <div className="player">
    <div className="stage-frame"><Video plan={visiblePlan} frame={Math.min(frame, last)} imageUrl={imageUrl} /></div>
    <div className="transport">
      <button type="button" disabled={preparing} onClick={toggleAnimation}>
        {playing ? 'Pause' : audioPlan ? 'Resume audio' : canPlayAudio ? 'Play silently' : 'Play'}
      </button>
      {canPlayAudio && !audioPlan && <button type="button" disabled={preparing} onClick={playAudio}>
        {preparing ? 'Preparing audio…' : 'Play with audio'}</button>}
      <input type="range" aria-label="Preview position" min="0" max={last} value={Math.min(frame, last)}
        onChange={(event) => {
          setPlaying(false);
          const next = Number(event.target.value);
          if (media.current) {
            media.current.pause();
            media.current.currentTime = next / visiblePlan.fps;
          }
          seek(next);
        }} />
      <span>{(frame / visiblePlan.fps).toFixed(1)} s</span>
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
      if (!saved.plan && saved.script.trim() && !looksLikePromptScript(saved.script)) {
        return requestPlan(saved.script, aspect, resolution, style, 'rules', promptPreset, captionLook,
          {directives: saved.directiveScript === saved.script ? saved.directives : null, direction: saved.direction});
      }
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
    if (!result.is_prompt_script) throw new Error('Include scene headings and the lines to narrate in your production prompt.');
    const settings = result.settings;
    const requestedVoice = settings.voice && (settings.voice === 'none' || health?.voices?.[settings.voice]) ? settings.voice : voice;
    const fittedLength = !result.directives?.some((item) => item.end_seconds != null)
      && settings.length_seconds >= 60 && settings.length_seconds <= 300 ? settings.length_seconds : null;
    const applied = {
      script: result.script, style: settings.style ?? style, aspect: settings.aspect ?? aspect,
      resolution: settings.resolution ?? resolution, captionLook: settings.caption_look ?? captionLook,
      directives: result.directives, direction: settings.direction_value ?? direction,
      promptPreset: settings.style && settings.style !== style ? null : promptPreset,
      voice: requestedVoice, music: settings.music ?? music, soundEffects: settings.sound_effects ?? soundEffects,
      audioEdit: {...audioEdit, target_seconds: fittedLength},
    };
    setScript(applied.script);
    if (settings.style && settings.style !== style) {
      setStyle(settings.style);
      setPromptPreset(null);
    }
    setAspect(applied.aspect);
    setResolution(applied.resolution);
    setCaptionLook(applied.captionLook);
    setVoice(applied.voice);
    setMusic(applied.music);
    setSoundEffects(applied.soundEffects);
    setAudioEdit(applied.audioEdit);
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
      player.current?.seekTo(scene.start, scene.id);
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
      let config = {script, aspect, resolution, style, captionLook, promptPreset, voice, music, soundEffects, audioEdit,
        directives: script === directiveScript ? directives : null, direction};
      let reviewed = plan && !draftChanged ? reviewOf(plan) : null;
      if (looksLikePromptScript(script)) {
        config = await applyPromptScript();
        const nextPlan = await requestPlan(config.script, config.aspect, config.resolution, config.style, director,
          config.promptPreset, config.captionLook, config);
        setPlan({...nextPlan, previewDirector: director});
        setSelected(nextPlan.scenes[0]?.id);
        reviewed = reviewOf(nextPlan);
      } else {
        await save();
      }
      const body = new FormData();
      body.append('project_id', project.id);
      body.append('video_id', video.id);
      body.append('script', config.script);
      body.append('aspect', config.aspect);
      body.append('resolution', config.resolution);
      body.append('style', config.style);
      body.append('caption_look', config.captionLook);
      if (config.promptPreset) body.append('prompt_preset', config.promptPreset);
      if (config.directives) body.append('directives', JSON.stringify(config.directives));
      if (config.direction) body.append('direction', config.direction);
      for (const [name, value] of Object.entries(directorFields(director))) body.append(name, value);
      body.append('voice', config.voice);
      body.append('music', config.music);
      body.append('sound_effects', String(config.soundEffects));
      const mix = audio ? config.audioEdit : {...config.audioEdit, trim_start: 0, trim_end: null};
      body.append('audio_edit', JSON.stringify(mix));
      if (reviewed) body.append('reviewed_storyboard', JSON.stringify(reviewed));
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

  function reviewOf(storyboard) {
    return {
      planner: storyboard.planner, director_model: storyboard.director_model,
      director_provider: storyboard.director_provider, planner_note: storyboard.planner_note,
      prompt_preset: storyboard.prompt_preset,
      scenes: storyboard.scenes.map((scene) => ({
        narration: scene.narration, visual: sceneVisual(scene), image_id: scene.image_id ?? null,
      })),
    };
  }

  const prepareAudio = () => api(endpoint + '/audio-preview', jsonRequest('POST', {
    video: {script, aspect, resolution, style, caption_look: captionLook, prompt_preset: promptPreset,
      directives: script === directiveScript ? directives : null, direction: direction || null},
    reviewed: reviewOf(plan), voice, music, sound_effects: soundEffects, recording_id: audio?.id ?? null,
    edit: audio ? audioEdit : {...audioEdit, trim_start: 0, trim_end: null},
  }));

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
      script, setScript, sample, director, setDirector, ai, chosenProvider, legacyDirector, wordCount, promptNote,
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
    previewPlayer={viewPlan && <PreviewPlayer key={JSON.stringify([plan, aspect, resolution, captionLook, audio, voice, music, soundEffects, audioEdit])}
      ref={player} plan={viewPlan} imageUrl={(id) => `${endpoint}/images/${id}`}
      prepareAudio={prepareAudio} canPlayAudio={!draftChanged && !busy && !looksLikePromptScript(script)} showError={setError} />}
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
