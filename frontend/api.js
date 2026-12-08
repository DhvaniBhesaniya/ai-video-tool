export async function api(url, options) {
  const response = await fetch(url, options);
  const data = await response.json().catch(() => null);
  if (!response.ok) {
    const detail = data?.detail;
    const error = new Error(typeof detail === 'string' ? detail : detail?.[0]?.msg ?? `Studio request failed (HTTP ${response.status}).`);
    error.status = response.status;
    throw error;
  }
  if (data === null) throw new Error('The studio returned an invalid response.');
  return data;
}

export const jsonRequest = (method, body) => ({
  method, headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body),
});

export const videoApi = (project, video) => `/api/projects/${project}/videos/${video}`;
export const videoUrl = (project, video) => `/?project=${project}&video=${video}`;
export const libraryUrl = (project) => project ? `/?project=${project}` : '/';
export const activeJob = (job) => ['queued', 'running'].includes(job?.state);
