const byId = id => document.getElementById(id);
byId('extensionId').textContent = chrome.runtime.id;

async function action(kind) {
  byId('share').disabled = true;
  try {
    const state = await chrome.runtime.sendMessage({kind});
    byId('status').textContent = state.message;
    byId('stop').hidden = !state.active;
  } catch (error) {
    byId('status').textContent = error.message;
  } finally {
    byId('share').disabled = false;
  }
}
byId('share').onclick = () => action('share');
byId('stop').onclick = () => action('stop');
action('status');
