// One native port represents one user-approved document. A reload changes documentId.
let current = null;

// A tab can vanish before tabs.remove() resolves. Let the native host receive
// the acknowledgement while rejecting further actions on that document.
function revoke(session) {
  session.revoked = true;
  if (!session.pending) disconnect(session);
}

function disconnect(session) {
  if (!session || current !== session) return;
  current = null;
  session.port.disconnect();
  chrome.action.setBadgeText({text: ''});
}

chrome.tabs.onRemoved.addListener(id => {
  if (current?.tabId === id) revoke(current);
});
chrome.tabs.onUpdated.addListener((id, info) => {
  if (current?.tabId === id && info.status === 'loading') revoke(current);
});

// This function runs in Chrome's isolated world. Commands are data, never JS source.
function operate(name, args) {
  const info = {targetId: args.target, title: document.title, url: location.href};
  if (name === 'browser_targets') return [info];
  if (name === 'browser_read') {
    const region = args.selector ? document.querySelector(args.selector) : document.body;
    if (!region) throw Error('Element not found');
    return {...info, text: region.innerText.slice(0, 40000)};
  }
  if (name === 'browser_eval') {
    const fields = {'document.title': document.title, 'location.hostname': location.hostname,
      'location.href': location.href, 'document.body.innerText': document.body.innerText.slice(0, 40000)};
    if (!Object.hasOwn(fields, args.expression)) throw Error('Unsupported read expression');
    return fields[args.expression];
  }
  if (name === 'browser_scroll') {
    if (args.direction === 'top') scrollTo(0, 0);
    else if (args.direction === 'bottom') scrollTo(0, document.documentElement.scrollHeight);
    else scrollBy(0, (args.direction === 'up' ? -1 : 1) * innerHeight * 0.8);
    return {scrollY};
  }
  if (name === 'browser_frames') {
    return [...document.querySelectorAll('iframe')].slice(0, 100).map((el, index) => ({
      index, title: el.title, src: el.getAttribute('src'), accessible: Boolean(el.contentDocument)
    }));
  }
  const element = name === 'browser_click_xy'
    ? document.elementFromPoint(args.x, args.y) : document.querySelector(args.selector);
  if (!element) throw Error('Element not found');
  if (name === 'browser_fill') {
    if (!(element instanceof HTMLInputElement || element instanceof HTMLTextAreaElement)
        || element.disabled || element.readOnly || ['password','file','hidden'].includes(element.type)) {
      throw Error('Choose an editable text field');
    }
    // Use the native setter so controlled form components observe the input event.
    const proto = element instanceof HTMLInputElement ? HTMLInputElement.prototype : HTMLTextAreaElement.prototype;
    Object.getOwnPropertyDescriptor(proto, 'value').set.call(element, args.text);
    element.dispatchEvent(new Event('input', {bubbles: true}));
    element.dispatchEvent(new Event('change', {bubbles: true}));
    return {filled: true};
  }
  if (name === 'browser_click' || name === 'browser_click_xy') {
    if (element.matches(':disabled')) throw Error('Element is disabled');
    element.scrollIntoView({block: 'center'});
    element.click();
    return {clicked: true};
  }
  throw Error('Unknown operation');
}

async function execute(session, name, args) {
  if (current !== session || session.revoked) throw Error('Sharing stopped');
  const {tabId, documentId} = session;
  if (args.target && args.target !== String(tabId)) throw Error('Tab not shared');
  if (name === 'browser_status' || name === 'browser_ensure') {
    return {connected: true, targetId: String(tabId)};
  }
  if (name === 'browser_close_tab') {
    await chrome.tabs.remove(tabId);
    return {closed: true};
  }
  if (name === 'browser_navigate' || name === 'browser_new_tab') {
    const url = new URL(args.url);
    if (!['https:', 'http:'].includes(url.protocol)) throw Error('Only HTTP(S) pages are supported');
    if (name === 'browser_new_tab') {
      const tab = await chrome.tabs.create({url: url.href});
      return {opened: true, requiresApproval: true, tabId: tab.id};
    }
    await chrome.tabs.update(tabId, {url: url.href});
    return {navigated: true, requiresApproval: true};
  }
  if (name === 'browser_screenshot') {
    // captureVisibleTab is window-scoped. Discard a capture if focus changed.
    const active = async () => (await chrome.tabs.query({active: true, windowId: session.windowId}))[0]?.id;
    if (await active() !== tabId) throw Error('Select the shared tab before taking a screenshot');
    const png = await chrome.tabs.captureVisibleTab(session.windowId, {format: 'png'});
    if (current !== session || session.revoked || await active() !== tabId) throw Error('Tab changed during capture');
    if (png.length > 900000) throw Error('PNG exceeds native message limit. Reduce the window size.');
    return {png: png.split(',')[1]};
  }
  const [result] = await chrome.scripting.executeScript({
    target: {tabId, documentIds: [documentId]}, func: operate, args: [name, {...args, target: String(tabId)}]
  });
  // Chromium can report an isolated-world exception as a null result.
  if (result?.result == null) throw Error('Page operation failed. Check the element and tab authorization.');
  return result.result;
}

async function share() {
  const [tab] = await chrome.tabs.query({active: true, currentWindow: true});
  if (!tab?.url || !/^https?:\/\//.test(tab.url) || tab.incognito) throw Error('请在普通 HTTP 或 HTTPS 网页上授权。');
  const [doc] = await chrome.scripting.executeScript({target: {tabId: tab.id}, func: () => location.origin});
  disconnect(current);
  const port = chrome.runtime.connectNative('org.ecowork.browser');
  const session = {port, tabId: tab.id, windowId: tab.windowId, documentId: doc.documentId, origin: doc.result};
  current = session;
  return new Promise((resolve, reject) => {
    const timer = setTimeout(() => {
      disconnect(session);
      reject(Error('连接超时，请检查本机助手。'));
    }, 5000);
    port.onDisconnect.addListener(() => {
      clearTimeout(timer);
      const message = chrome.runtime.lastError?.message || '连接已关闭';
      disconnect(session);
      reject(Error(message + ' 请让 DSH 检查安装目录和扩展 ID。'));
    });
    port.onMessage.addListener(async request => {
      if (current !== session) return;
      if (request.ready) {
        clearTimeout(timer);
        chrome.action.setBadgeText({text: 'ON'});
        resolve();
        return;
      }
      const reply = {id: request.id};
      session.pending = true;
      try { reply.value = await execute(session, request.name, request.args); }
      catch (error) { reply.error = error.message; }
      session.pending = false;
      if (current === session) port.postMessage(reply);
      if (session.revoked) setTimeout(() => disconnect(session), 300);
    });
  });
}

chrome.runtime.onMessage.addListener((msg, sender, respond) => {
  if (sender.url !== chrome.runtime.getURL('popup.html')) return;
  (async () => {
    if (msg.kind === 'stop') disconnect(current);
    if (msg.kind === 'share') await share();
    respond({active: Boolean(current), message: current ? '接管中 · ' + current.origin : '当前未共享标签页'});
  })().catch(error => respond({active: Boolean(current), message: error.message}));
  return true;
});
