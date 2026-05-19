let sessionId = null;
let currentCase = null;
let recognition = null;
let audioCtx = null;
let micStream = null;
let liveSocket = null;
let liveNode = null;
let liveSource = null;
let liveActive = false;

const $ = (id) => document.getElementById(id);
const NOTE_KEY = 'neuro-sherlock-notes';
const CASE_SPRITES = {
  museum_watch: '/static/assets/sprites/museum_watch-sheet.svg',
  clinic_poison: '/static/assets/sprites/clinic_poison-sheet.svg',
  server_room: '/static/assets/sprites/server_room-sheet.svg',
};

function add(role, text) {
  const d = document.createElement('div');
  d.className = 'msg ' + role;
  d.textContent = text;
  $('messages').appendChild(d);
  $('messages').scrollTop = $('messages').scrollHeight;
  try {
    $('ping').volume = Number($('volumeRange').value) / 100;
    const p = $('ping').play();
    if (p && typeof p.catch === 'function') p.catch(() => {});
  } catch {}
}

async function api(path, opts = {}) {
  const r = await fetch(path, { headers: { 'content-type': 'application/json' }, ...opts });
  if (!r.ok) throw new Error(await r.text());
  return r.json();
}

function setCaseSprite(caseId) {
  const s = $('suspectSprite');
  const sprite = CASE_SPRITES[caseId] || CASE_SPRITES.museum_watch;
  s.style.setProperty('--sprite-sheet', `url('${sprite}')`);
  s.dataset.case = caseId || 'museum_watch';
}

function setEmotion(kind) {
  const s = $('suspectSprite');
  s.classList.remove('neutral', 'nervous', 'angry');
  s.classList.add(kind || 'neutral');
}

function emotionFromText(text) {
  const t = (text || '').toLowerCase();
  if (/лож|камера|улика|лог|ключ|противореч|поймал|вина/.test(t)) return 'angry';
  if (/где|когда|08:40|21:05|23:30|мотив|долг|жалоб/.test(t)) return 'nervous';
  return 'neutral';
}

async function loadCases() {
  const data = await api('/api/cases');
  $('caseSelect').innerHTML = data.cases.map(c => `<option value="${c.id}">${c.title}</option>`).join('');
  await showEvidence($('caseSelect').value);
}

async function showEvidence(id) {
  currentCase = await api('/api/cases/' + id);
  setCaseSprite(currentCase.id);
  $('caseBadge').textContent = currentCase.id;
  $('caseTitle').textContent = currentCase.title;
  $('caseSummary').textContent = currentCase.summary;
  $('timelineList').innerHTML = currentCase.timeline.map(x => `<li>${x}</li>`).join('');
  $('evidenceList').innerHTML = currentCase.evidence.map(e => `<li><b>${e.title}</b><br>${e.content}</li>`).join('');
}

function transitionToGame() {
  $('startMenu').classList.remove('active');
  $('startMenu').classList.add('fade-out');
  setTimeout(() => $('gameScene').classList.add('active'), 260);
}

async function startCase() {
  const id = $('caseSelect').value;
  await showEvidence(id);
  const d = await api(`/api/cases/${id}/start`, { method: 'POST' });
  sessionId = d.session_id;
  localStorage.setItem('neuro-sherlock-session', sessionId);
  $('messages').innerHTML = '';
  $('verdict').innerHTML = '';
  add('system', d.case.title);
  add('suspect', d.suspect_reply);
  setEmotion('neutral');
  $('sendBtn').disabled = false;
  $('catchBtn').disabled = false;
  $('liveBtn').disabled = false;
  transitionToGame();
}

async function sendMessage() {
  const text = $('msg').value.trim();
  if (!text || !sessionId) return;
  add('player', text);
  setEmotion(emotionFromText(text));
  $('msg').value = '';
  const d = await api(`/api/sessions/${sessionId}/message`, {
    method: 'POST',
    body: JSON.stringify({ message: text }),
  });
  add('suspect', d.suspect_reply);
  setEmotion(emotionFromText(d.suspect_reply));
}

async function submitContradiction() {
  const explanation = $('explanation').value.trim();
  if (!explanation || !sessionId) return;
  const d = await api(`/api/sessions/${sessionId}/contradiction`, {
    method: 'POST',
    body: JSON.stringify({ explanation }),
  });
  const v = d.verdict;
  setEmotion(v.strength === 'proven_contradiction' ? 'angry' : v.strength === 'weak_contradiction' ? 'nervous' : 'neutral');
  $('contradiction').classList.add('hidden');
  const strengthLabels = {
    proven_contradiction: 'Противоречие доказано',
    weak_contradiction: 'Слабое противоречие / сильная зацепка',
    no_contradiction: 'Противоречие не доказано',
  };
  const classLabels = {
    self_contradiction: 'самопротиворечие',
    evidence_contradiction: 'противоречие улике',
    temporal_impossibility: 'невозможность по времени',
    motive_exposure: 'мотив / зацепка',
    none: 'нет противоречия',
  };
  const conflictHtml = (d.conflicts || []).map(c => `<span class="conflict"><b>${c.type === 'evidence' ? 'улика' : 'реплика'}:</b> ${c.title || c.text || c.id}</span>`).join('');
  $('verdict').innerHTML = `<div class="verdict ${v.strength}"><h3>${strengthLabels[v.strength] || v.strength}</h3><p><b>Класс:</b> ${classLabels[v.classification] || v.classification}</p><p>${v.rationale}</p><p><b>Уверенность:</b> ${Math.round(Number(v.confidence) * 100)}%</p><div class="conflicts">${conflictHtml}</div></div>`;
}

async function loadMics() {
  const sel = $('micSelect');
  try {
    const devices = await navigator.mediaDevices.enumerateDevices();
    const mics = devices.filter(d => d.kind === 'audioinput');
    sel.innerHTML = (mics.length ? mics : [{ deviceId: '', label: 'Микрофон по умолчанию' }]).map((d, i) => `<option value="${d.deviceId}">${d.label || 'Микрофон ' + (i + 1)}</option>`).join('');
  } catch (e) {
    sel.innerHTML = '<option>Нет доступа</option>';
    $('micStatus').textContent = 'Браузер не дал список микрофонов.';
  }
}

async function testMic() {
  try {
    if (micStream) micStream.getTracks().forEach(t => t.stop());
    micStream = await navigator.mediaDevices.getUserMedia({ audio: { deviceId: $('micSelect').value ? { exact: $('micSelect').value } : undefined } });
    audioCtx = new (window.AudioContext || window.webkitAudioContext)();
    const src = audioCtx.createMediaStreamSource(micStream);
    const analyser = audioCtx.createAnalyser();
    analyser.fftSize = 256;
    src.connect(analyser);
    const data = new Uint8Array(analyser.frequencyBinCount);
    $('micStatus').textContent = 'Голос проверяется: говорите в микрофон.';
    function tick() {
      if (!micStream) return;
      analyser.getByteFrequencyData(data);
      const avg = data.reduce((a, b) => a + b, 0) / data.length;
      $('micMeter').style.width = Math.min(100, avg * 1.8) + '%';
      requestAnimationFrame(tick);
    }
    tick();
    await loadMics();
  } catch (e) {
    $('micStatus').textContent = 'Микрофон недоступен: ' + e.message;
  }
}

function floatToPcm16Base64(input) {
  const buf = new ArrayBuffer(input.length * 2);
  const view = new DataView(buf);
  for (let i = 0; i < input.length; i++) {
    const s = Math.max(-1, Math.min(1, input[i]));
    view.setInt16(i * 2, s < 0 ? s * 0x8000 : s * 0x7fff, true);
  }
  let binary = '';
  const bytes = new Uint8Array(buf);
  for (let i = 0; i < bytes.length; i++) binary += String.fromCharCode(bytes[i]);
  return btoa(binary);
}

async function toggleLiveAudio() {
  if (liveActive) {
    liveActive = false;
    if (liveSocket && liveSocket.readyState === WebSocket.OPEN) liveSocket.send(JSON.stringify({ type: 'close' }));
    if (liveNode) liveNode.disconnect();
    if (liveSource) liveSource.disconnect();
    $('liveBtn').textContent = 'Живой голос';
    $('micStatus').textContent = 'Gemini Live остановлен.';
    return;
  }
  if (!sessionId) return;
  if (!micStream) await testMic();
  const proto = location.protocol === 'https:' ? 'wss:' : 'ws:';
  liveSocket = new WebSocket(`${proto}//${location.host}/api/live/${sessionId}`);
  liveSocket.onmessage = (event) => {
    const msg = JSON.parse(event.data);
    if (msg.type === 'ready') $('micStatus').textContent = `Live transport: ${msg.provider}, ${msg.input_mime_type}`;
    if (msg.type === 'transcript') { add('suspect', msg.suspect_reply); setEmotion(emotionFromText(msg.suspect_reply)); }
    if (msg.type === 'audio_response') $('micStatus').textContent = `Gemini Live audio bytes: ${msg.output_audio_bytes}`;
    if (msg.type === 'audio_ack') $('micStatus').textContent = `PCM принято backend: ${msg.input_audio_bytes} bytes`;
    if (msg.type === 'live_error') $('micStatus').textContent = `Live error: ${msg.message}`;
  };
  liveSocket.onopen = async () => {
    liveActive = true;
    $('liveBtn').textContent = 'Остановить';
    const ctx = audioCtx || new (window.AudioContext || window.webkitAudioContext)({ sampleRate: 16000 });
    audioCtx = ctx;
    liveSource = ctx.createMediaStreamSource(micStream);
    liveNode = ctx.createScriptProcessor(4096, 1, 1);
    liveNode.onaudioprocess = (e) => {
      if (!liveActive || liveSocket.readyState !== WebSocket.OPEN) return;
      const pcm = floatToPcm16Base64(e.inputBuffer.getChannelData(0));
      liveSocket.send(JSON.stringify({ type: 'audio_chunk', audio_base64: pcm }));
    };
    liveSource.connect(liveNode);
    liveNode.connect(ctx.destination);
  };
}

function setupSpeech() {
  const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (!SR) {
    $('talkBtn').title = 'SpeechRecognition не поддерживается';
    return;
  }
  recognition = new SR();
  recognition.lang = 'ru-RU';
  recognition.interimResults = false;
  recognition.onresult = e => { $('msg').value = e.results[0][0].transcript; sendMessage(); };
  recognition.onerror = e => { $('micStatus').textContent = 'Ошибка распознавания: ' + e.error; };
}

$('caseSelect').onchange = e => showEvidence(e.target.value);
$('startBtn').onclick = startCase;
$('continueBtn').onclick = () => transitionToGame();
$('backToMenu').onclick = () => { $('gameScene').classList.remove('active'); $('startMenu').classList.add('active'); $('startMenu').classList.remove('fade-out'); };
$('sendBtn').onclick = sendMessage;
$('msg').onkeydown = e => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); sendMessage(); } };
$('talkBtn').onclick = () => { if (recognition) recognition.start(); else $('msg').focus(); };
$('liveBtn').onclick = toggleLiveAudio;
$('catchBtn').onclick = () => $('contradiction').classList.remove('hidden');
$('closeAccuse').onclick = () => $('contradiction').classList.add('hidden');
$('submitBtn').onclick = submitContradiction;
$('testMicBtn').onclick = testMic;
$('notebook').onclick = () => $('notebook').classList.toggle('open');
$('saveNotesBtn').onclick = e => { e.stopPropagation(); localStorage.setItem(NOTE_KEY, $('notesArea').value); $('saveNotesBtn').textContent = 'Сохранено'; setTimeout(() => $('saveNotesBtn').textContent = 'Сохранить заметки', 900); };
$('notesArea').onclick = e => e.stopPropagation();
$('notesArea').value = localStorage.getItem(NOTE_KEY) || '';

loadCases();
loadMics();
setupSpeech();
