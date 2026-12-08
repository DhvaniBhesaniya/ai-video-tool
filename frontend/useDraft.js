import {useCallback, useEffect, useRef, useState} from 'react';
import {api, jsonRequest} from './api.js';

export function useDraft(endpoint, initialRevision, initialDraft, currentDraft, paused) {
  const revision = useRef(initialRevision);
  const saved = useRef(JSON.stringify(initialDraft));
  const queue = useRef(Promise.resolve());
  const [saveError, setSaveError] = useState(null);
  const [saving, setSaving] = useState(false);
  const current = JSON.stringify(currentDraft);
  const conflicted = saveError?.status === 409;

  const save = useCallback((snapshot) => {
    const request = queue.current.then(async () => {
      if (snapshot === saved.current) return;
      setSaving(true);
      setSaveError(null);
      try {
        const result = await api(endpoint, jsonRequest('PUT', {revision: revision.current, draft: JSON.parse(snapshot)}));
        revision.current = result.revision;
        saved.current = snapshot;
      } catch (error) {
        setSaveError(error);
        throw error;
      } finally {
        setSaving(false);
      }
    });
    queue.current = request.catch(() => {});
    return request;
  }, [endpoint]);

  useEffect(() => {
    if (paused || conflicted || saved.current === current) return;
    const timer = setTimeout(() => {save(current).catch(() => {});}, 400);
    return () => clearTimeout(timer);
  }, [current, paused, save, conflicted]);

  useEffect(() => {
    function preventDiscard(event) {
      if (current !== saved.current) event.preventDefault();
    }
    window.addEventListener('beforeunload', preventDiscard);
    return () => window.removeEventListener('beforeunload', preventDiscard);
  }, [current]);

  return {save: () => save(current), saveError, saving, dirty: saved.current !== current};
}
