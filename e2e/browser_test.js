// Needs: npm i jsdom (Node 20+). Runs the real page against the real Genie and MCP server.
const { JSDOM } = require('jsdom');
const BASE = 'http://127.0.0.1:3001';
const sleep = ms => new Promise(r => setTimeout(r, ms));
(async () => {
  const html = await (await fetch(BASE + '/')).text();
  const dom = new JSDOM(html, { url: BASE + '/', runScripts: 'dangerously', pretendToBeVisual: true,
    beforeParse(w) { w.fetch = (u, o) => fetch(new URL(u, BASE), o); w.TextDecoder = TextDecoder; } });
  const w = dom.window, d = w.document, $ = s => d.querySelector(s);
  const wait = async (f, what, ms = 20000) => { const t = Date.now(); while (Date.now() - t < ms) { try { const v = f(); if (v) return v; } catch (e) {} await sleep(100); } throw new Error('timed out waiting for ' + what); };
  const submit = f => f.dispatchEvent(new w.Event('submit', { cancelable: true }));
  const log = []; const ok = n => { log.push(n); console.log('PASS', n); };

  $('#em').value = 'e2e@x.co'; $('#pw').value = 'long-password'; $('#diet').value = 'nonveg'; $('#city').value = 'Pune'; $('#adr').value = '1 Test Road';
  submit($('#authForm')); await wait(() => $('#app').style.display === 'grid', 'app after signup'); ok('signup shows the app');

  $('#m').value = 'a dessert please'; submit($('#sendForm'));
  await wait(() => d.querySelectorAll('.dish').length > 0, 'dish cards'); ok('chat shows real dish cards');
  await wait(() => /Total Rs/.test($('#cart').textContent), 'cart panel'); ok('cart panel filled from the real cart');
  await wait(() => $('.preview'), 'preview card'); ok('order preview card shown');
  const link = await wait(() => $('.preview a'), 'approval link'); ok('approval link present for a signed-up account');

  // Confirming before approving must fail
  [...d.querySelectorAll('.preview button')].find(b => b.textContent.startsWith('Confirm')).click();
  await wait(() => /approve/i.test($('#log').textContent), 'refusal before approval'); ok('confirm without approval is refused');

  // Re-preview, approve with the password, then confirm
  $('#m').value = 'a dessert please'; submit($('#sendForm'));
  await wait(() => d.querySelectorAll('.preview').length > 0, 'second preview');
  const href = $('.preview a').href;
  const bad = await fetch(href, { method: 'POST', headers: { 'content-type': 'application/x-www-form-urlencoded' }, body: 'password=wrong' });
  if (bad.status !== 401) throw new Error('wrong password not rejected'); ok('wrong approval password rejected');
  const good = await fetch(href, { method: 'POST', headers: { 'content-type': 'application/x-www-form-urlencoded' }, body: 'password=long-password' });
  if (good.status !== 200) throw new Error('approval failed ' + good.status); ok('approval with the real password accepted');
  [...d.querySelectorAll('.preview button')].find(b => b.textContent.startsWith('Confirm')).click();
  await wait(() => /Order O\w+ placed/.test($('#log').textContent), 'order placed'); ok('order placed after approval and confirmation');
  await wait(() => d.querySelectorAll('#steps li.on').length >= 1, 'tracking timeline'); ok('live tracking timeline shows a real status');
  await wait(() => /Cart|Empty/.test($('#cart').textContent) && !/Total Rs/.test($('#cart').textContent), 'cart emptied'); ok('cart emptied after the order');
  const dom2 = new JSDOM(html, { url: BASE + '/', runScripts: 'dangerously', pretendToBeVisual: true,
    beforeParse(w2) { w2.fetch = (u, o) => fetch(new URL(u, BASE), o); w2.TextDecoder = TextDecoder; } });
  const d2 = dom2.window.document; d2.querySelector('#authSwap').click();
  d2.querySelector('#em').value = 'e2e@x.co'; d2.querySelector('#pw').value = 'wrong-password';
  d2.querySelector('#authForm').dispatchEvent(new dom2.window.Event('submit', { cancelable: true }));
  await wait(() => d2.querySelector('#authMsg').textContent.length > 0, 'login error'); ok('login with a wrong password shows an error');
  d2.querySelector('#pw').value = 'long-password';
  d2.querySelector('#authForm').dispatchEvent(new dom2.window.Event('submit', { cancelable: true }));
  await wait(() => d2.querySelector('#app').style.display === 'grid', 'app after login'); ok('login with the right password shows the app');
  console.log('E2E OK:', log.length, 'checks'); process.exit(0);
})().catch(e => { console.error('E2E FAILED:', e.message); process.exit(1); });
