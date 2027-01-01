// A Set made somewhere else (Soundings, the AI Navigator) and handed to the Set editor: opened there, unsaved, for the member to check.
let n = 0;
export function openDraft(model, message) {
  try { window.sessionStorage.setItem("mn_new_set", JSON.stringify({ model, message })); } catch (e) { /* private window */ }
  window.location.hash = `canvas/sets/draft-${Date.now()}-${++n}`;          // new each time, so a second draft opens over the first
}
