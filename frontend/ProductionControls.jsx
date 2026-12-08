import React from 'react';

const layouts = {
  auto: 'Automatic', spotlight: 'Spotlight', connect: 'Connected diagram', compare: 'Side-by-side comparison',
  organize: 'Checklist', countdown: 'Timer', scroll: 'Phone action', climb: 'Steps',
};
const motions = {enter: 'Slide in', think: 'Think', point: 'Point', pulse: 'Pulse', reveal: 'Reveal', highlight: 'Emphasis'};
const props = {
  default: 'Automatic', phone: 'Phone', checklist: 'Checklist', clock: 'Clock', stairs: 'Stairs',
  lightbulb: 'Light bulb', chart: 'Chart', brain: 'Brain', book: 'Book', target: 'Target',
  plant: 'Plant', battery: 'Battery', reward: 'Reward', cloud: 'Cloud', gear: 'Gear',
};

export const sceneVisual = ({template, motion, prop, secondary, action, queries = [], camera = 'auto', transition = 'auto',
  headline = '', beat = null}) => ({template, motion, prop, secondary, action, queries, camera, transition, headline, beat});

function Choice({label, value, options, onChange, disabled}) {
  return <label>{label}
    <select value={value} disabled={disabled} onChange={(event) => onChange(event.target.value)}>
      {Object.entries(options).map(([id, name]) => <option key={id} value={id}>{name}</option>)}
    </select>
  </label>;
}

export function SceneControls({plan, selected, selectScene, updateScene, regenerate, blocked, revising}) {
  const scene = plan.scenes.find(({id}) => id === selected);
  if (!scene) return null;
  const kinetic = plan.style === 'kinetic_typography';
  return <section className="production-settings" aria-label="Scene editor">
    <label>Scene
      <select aria-label="Scene" value={selected} onChange={(event) => selectScene(event.target.value)}>
        {plan.scenes.map((item, index) => <option key={item.id} value={item.id}>
          {index + 1} · {item.narration.split(/\s+/).slice(0, 7).join(' ')}
        </option>)}
      </select>
    </label>
    <p className="muted note">{scene.narration}</p>
    <div className="settings">
      {!kinetic && <Choice label="Layout" value={scene.action} options={{
        ...layouts, narration: 'Narration text', ...(scene.beat ? {story: 'Story animation'} : {}),
      }} disabled={blocked}
        onChange={(action) => updateScene(scene.id, {action})} />}
      <Choice label="Animation" value={scene.motion} options={motions} disabled={blocked}
        onChange={(motion) => updateScene(scene.id, {motion})} />
      {!kinetic && !['story', 'narration'].includes(scene.action) && <>
        <Choice label="Main prop" value={scene.prop} options={props} disabled={blocked}
          onChange={(prop) => updateScene(scene.id, {prop})} />
        <Choice label="Second prop" value={scene.secondary} options={props} disabled={blocked}
          onChange={(secondary) => updateScene(scene.id, {secondary})} />
      </>}
    </div>
    <div className="actions">
      <button type="button" className="secondary" disabled={blocked} onClick={regenerate}>
        {revising ? 'Regenerating…' : 'Regenerate scene'}
      </button>
    </div>
  </section>;
}

export const initialAudioEdit = {
  narration_level: 100, music_level: 24, effects_level: 70, trim_start: 0, trim_end: null, target_seconds: null,
};

export function AudioControls({edit, setEdit, hasRecording, music, effects}) {
  function field(key, value) {
    setEdit((current) => ({...current, [key]: value}));
  }
  return <details className="production-settings">
    <summary>Audio mix and length</summary>
    <div className="settings">
      {[
        ['narration_level', 'Narration level', false],
        ['music_level', 'Music level', music === 'none'],
        ['effects_level', 'Effects level', !effects],
      ].map(([key, label, disabled]) => <label key={key}>{label} <output>{edit[key]}%</output>
        <input aria-label={label} type="range" min="0" max="150" disabled={disabled} value={edit[key]}
          onChange={(event) => field(key, Number(event.target.value))} />
      </label>)}
      <label>Target length (seconds)
        <input type="number" min="60" max="300" step="1" placeholder="Natural" value={edit.target_seconds ?? ''}
          onChange={(event) => field('target_seconds', event.target.value ? Number(event.target.value) : null)} />
      </label>
      {hasRecording && <>
        <label>Trim start (seconds)
          <input type="number" min="0" max="600" step=".01" value={edit.trim_start}
            onChange={(event) => field('trim_start', Number(event.target.value))} />
        </label>
        <label>Trim end (seconds)
          <input type="number" min="0" max="600" step=".01" placeholder="End of recording" value={edit.trim_end ?? ''}
            onChange={(event) => field('trim_end', event.target.value ? Number(event.target.value) : null)} />
        </label>
      </>}
    </div>
    <p className="muted note">Leave target length blank for the narration's natural pace. Use 60–300 seconds to fit a specific length.</p>
  </details>;
}
