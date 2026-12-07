"""Robot-agnostic helpers shared by skills and the agent runtime.

Everything here is generic: error wrapping, input parsing, speech, angle math.
Robot-specific helpers (environment lookups, lift heights, camera intrinsics,
Korean announcement phrasing, …) belong in the robot package's own
``utils`` module — see ``kcare_robot/utils.py`` for the reference layout.
"""

import io
import math
import threading
import time

import numpy as np

from robot_agent.connect.helpers import get_attrs, set_atrrs, update_dict  # noqa: F401
from robot_agent.connect.helpers import evaluate
from robot_agent.safe_parse import parse_kwargs
from robot_agent.connect.llm import init_llm_client
from robot_agent.connect.parallel import run_parallel, run_parallel_check  # noqa: F401
from robot_agent.connect.serde import dict2str, str2dict  # noqa: F401
from robot_agent.skill_configs import DO_TEXT2VOICE

try:
    from langdetect import detect as detect_lang
    from gtts import gTTS
    from pydub import AudioSegment
    import sounddevice as sd

except Exception as e:
    print(e)


# ---------------------------------------------------------------------------
# LLM access
# ---------------------------------------------------------------------------

_llm_client = None          # the one client of a robot without AI role cards
_card_client = None         # with them: (cfg, client) of the last config a client was built from
_llm_client_lock = threading.Lock()


def _llm(llm_cfg: dict | None = None):
    """The LLM client for utility calls (translation, phrasing). With AI role cards: *llm_cfg* when given, else the
    ``translate`` card, else the ``llm`` card, looked up at every call. Without: one client, made at the first use."""
    if _cards_on():
        return _card_llm(llm_cfg)
    global _llm_client
    if _llm_client is None:
        with _llm_client_lock:
            if _llm_client is None:              # double-checked locking
                cfg = llm_cfg
                if not cfg:
                    from robot_agent.state import current
                    cfg = current().dm.active_llm_config()
                _llm_client = init_llm_client(cfg=cfg)
    return _llm_client


def _cards_on() -> bool:
    try:
        from robot_agent.state import current
        return bool(getattr(current().dm, 'cards_on', False))
    except Exception:                            # noqa: BLE001 - no running agent: no cards
        return False


def _card_llm(llm_cfg: dict | None):
    global _card_client
    cfg = llm_cfg
    if not cfg:
        from robot_agent.state import current
        from robot_agent.core.ai_cards import step_llm
        dm = current().dm
        card = step_llm(dm, 'translate') or step_llm(dm, getattr(dm, 'main_card', 'vlm'))   # the main card, never another connection
        if card is not None:
            return card
        cfg = dm.active_llm_config()
    if cfg.get('name') == 'pool':                # a look-up of the connection's client: never cached
        return init_llm_client(cfg=cfg)
    key = repr(sorted(cfg.items()))
    with _llm_client_lock:                       # parallel skills share one client per config
        if _card_client is None or _card_client[0] != key:
            _card_client = (key, init_llm_client(cfg=cfg))
        return _card_client[1]


def translate(text: str, to_language: str = 'korean', llm_cfg: dict | None = None) -> str:
    """Translate *text* into *to_language* using the active LLM."""
    import threading
    from .core import run_control          # a Stop interrupts the wait (legacy open-loop path); the closed loop does not call this
    box: dict = {}
    done = threading.Event()

    def work():
        try:
            box['v'] = _llm(llm_cfg).chat(prompt=f'Translate to daily {to_language}. Output result only: {text}')
        except BaseException as e:      # noqa: BLE001 - re-raised below
            box['e'] = e
        finally:
            done.set()
    threading.Thread(target=work, name='translate', daemon=True).start()
    while not done.wait(0.05):
        if run_control.cancel_requested():
            try:
                from .interact.run_manager import RunCancelled as _Stop
            except Exception:           # noqa: BLE001
                _Stop = RuntimeError
            raise _Stop('translate interrupted by Stop')
    if 'e' in box:
        raise box['e']
    return box['v']


# ---------------------------------------------------------------------------
# Speech
# ---------------------------------------------------------------------------
# The plan-level announcer owns milestone speech; the closed-loop driver mutes
# skill-level TTS to avoid double-speak. text2voice honors this flag unless
# called with force=True (the announcer path).
_SKILL_TTS_MUTED = False


def set_skill_tts_muted(v: bool):
    global _SKILL_TTS_MUTED
    _SKILL_TTS_MUTED = bool(v)


def skill_tts_muted() -> bool:
    return _SKILL_TTS_MUTED


_TTS_LANGS = ('ko', 'en')


def text2voice(text, lang=None, run_thread=True, slow=False, force=False):
    """Speak *text* through the local audio device via gTTS.

    Args:
        lang: ``'ko'`` / ``'en'``; auto-detected from *text* when
            None. Anything else is spoken with the English voice.
        run_thread: play in the background instead of blocking the caller.
        force: speak even while skill-level TTS is muted (announcer path).
    """
    if _SKILL_TTS_MUTED and not force:
        return
    if not DO_TEXT2VOICE:
        return

    lang = detect_lang(text) if lang is None else lang
    lang = lang if lang in _TTS_LANGS else 'en'

    def func():
        try:
            spk = gTTS(text=text, lang=lang, slow=slow)
            mp3_fp = io.BytesIO()
            spk.write_to_fp(mp3_fp)
            mp3_fp.seek(0)

            audio = AudioSegment.from_file(mp3_fp, format='mp3')
            audio = audio.set_channels(1).set_frame_rate(44100)
            samples = np.array(audio.get_array_of_samples()).astype(np.float32)
            samples /= np.iinfo(audio.array_type).max

            sd.play(samples, samplerate=audio.frame_rate)
            sd.wait()
            return True
        except Exception as e:
            print(e)
            return False

    if run_thread:
        threading.Thread(target=func, daemon=True).start()
    else:
        func()


# ---------------------------------------------------------------------------
# Listening (HRI skills)
# ---------------------------------------------------------------------------
# Two ways to hear the user, picked per call by the skill:
#   * the robot's own microphone — record_phrase() + speech_to_text();
#   * the dashboard's browser mic — listen_dashboard(), answered through
#     POST /agent/listen/{id} (api/agent.py) calling submit_transcript().

MIC_SAMPLERATE = 16000       # what the Whisper server expects
_MIC_BLOCK = 1024            # samples per callback, ~64 ms at 16 kHz
_PREROLL_SEC = 0.3           # kept from before onset so the first syllable survives


def play_audio(audio, samplerate: int = MIC_SAMPLERATE) -> bool:
    """Play mono float32 audio on the robot speaker, blocking until it ends.

    Used to echo a recording back to the person instead of reading a transcript
    out loud: they hear exactly what the microphone captured, so a name or a
    word the recogniser mangled is still checkable.

    Returns False when it could not play — `sounddevice` is imported at the top
    of this module inside a try/except, so `sd` may not exist at all — letting
    the caller fall back to speaking.
    """
    _sd = globals().get('sd')
    if _sd is None or audio is None:
        return False
    try:
        samples = np.asarray(audio, dtype=np.float32).reshape(-1)
        if samples.size == 0:
            return False
        _sd.play(samples, samplerate=samplerate)
        _sd.wait()
        return True
    except Exception as e:
        print(f'[play_audio] {e}')
        return False


# Earcons around a listen. A blind user cannot see that the mic is open: two rising notes say "your turn" (played
# to the end before the mic opens, so the recording does not start with them), two falling ones "got it" (the
# phrase was taken). Low notes (600 / 900 Hz): older ears lose the high ones. The dashboard plays the same tones
# (robotapp lib/hriVoice.ts playEarcon).
EARCON_NOTES = {'listen': (600, 900), 'heard': (900, 600)}      # Hz, one after the other
EARCON_NOTE_SEC = {'listen': 0.075, 'heard': 0.06}
EARCON_LEAD_SEC = 0.05          # silence first: a speaker waking up swallowed the start of a sound
EARCON_GAP_SEC = 0.1            # after the "your turn" tone, before the mic opens
EARCON_SAMPLERATE = 44100       # what text2voice plays at: kcare-3's speaker (Jetson APE) refuses 16 kHz


def earcon(kind: str, volume: float = 0.3, samplerate: int = EARCON_SAMPLERATE) -> np.ndarray:
    """The `kind` tone ('listen' | 'heard') as float32 mono samples: sine notes with 10 ms fades."""
    n = int(EARCON_NOTE_SEC[kind] * samplerate)
    t = np.arange(n) / samplerate
    fade = np.minimum(1.0, np.minimum(t, t[::-1]) / 0.01)
    notes = [np.sin(2 * np.pi * f * t) * fade for f in EARCON_NOTES[kind]]
    return (np.concatenate([np.zeros(int(EARCON_LEAD_SEC * samplerate)), *notes]) * volume).astype(np.float32)


def play_earcon(kind: str, volume: float = 0.3) -> bool:
    """Play an earcon on the robot speaker, blocking; False when off (volume 0) or it could not play."""
    if not volume or volume <= 0:
        return False
    return play_audio(earcon(kind, volume=float(volume)), samplerate=EARCON_SAMPLERATE)


# Alarm: a two-tone siren on the robot speaker when help is called (kcare call_119). A blind user hears that the
# call was made, and so does anyone else in the house. Low notes again (880 / 660 Hz), 0.35 s each.
ALARM_NOTES = (880, 660)
ALARM_NOTE_SEC = 0.35


def alarm(volume: float = 0.6, cycles: int = 3, samplerate: int = EARCON_SAMPLERATE) -> np.ndarray:
    """`cycles` x (high, low) siren notes with 15 ms fades, float32 mono."""
    n = int(ALARM_NOTE_SEC * samplerate)
    t = np.arange(n) / samplerate
    fade = np.minimum(1.0, np.minimum(t, t[::-1]) / 0.015)
    notes = [np.sin(2 * np.pi * f * t) * fade for f in ALARM_NOTES] * max(1, int(cycles))
    return (np.concatenate([np.zeros(int(EARCON_LEAD_SEC * samplerate)), *notes]) * volume).astype(np.float32)


def play_alarm(volume: float = 0.6, cycles: int = 3) -> bool:
    """Play the alarm on the robot speaker, blocking; False when off (volume 0) or it could not play."""
    if not volume or volume <= 0:
        return False
    return play_audio(alarm(float(volume), int(cycles)), samplerate=EARCON_SAMPLERATE)


def _mic_energy(block: np.ndarray) -> float:
    """RMS on the same x1e5 scale pydevice.audio.Micro thresholds against."""
    return float(np.sqrt(np.mean(np.square(block, dtype=np.float64)))) * 1e5


def segment_phrase(blocks, samplerate: int = MIC_SAMPLERATE, max_sec: float = 8.0,
                   silence_sec: float = 1.5, energy_threshold: float = 800,
                   min_phrase_sec: float = 0.3, wait_sec: float | None = None):
    """Cut one spoken phrase out of a stream of float32 mono audio blocks.

    Energy VAD: a block louder than `energy_threshold` is speech. Recording
    starts at the first speech block (plus a short pre-roll) and ends once
    `silence_sec` passes without speech, or `max_sec` after onset. Returns None
    when nobody starts talking within `wait_sec` (default `max_sec`), when the
    stream runs out first, or when the speech was shorter than `min_phrase_sec`
    (a cough, a door).

    Time is counted in samples, not wall clock, so this is exact on recorded
    or synthetic audio as well as a live stream.
    """
    wait_sec = max_sec if wait_sec is None else wait_sec
    preroll_n = int(_PREROLL_SEC * samplerate)
    pre: list[np.ndarray] = []
    phrase: list[np.ndarray] = []
    t = 0                     # samples consumed
    onset = last_voice = None
    voiced = 0                # samples in blocks above threshold

    for block in blocks:
        block = np.asarray(block, dtype=np.float32).reshape(-1)
        n = len(block)
        loud = _mic_energy(block) > energy_threshold
        t += n
        if onset is None:
            if not loud:
                pre.append(block)
                while pre and sum(len(b) for b in pre) - len(pre[0]) >= preroll_n:
                    pre.pop(0)
                if t >= wait_sec * samplerate:
                    return None
                continue
            onset = t - n
            phrase = pre + [block]
            pre = []
        else:
            phrase.append(block)
        if loud:
            last_voice = t
            voiced += n
        if t - last_voice >= silence_sec * samplerate or t - onset >= max_sec * samplerate:
            break
    else:
        if onset is None:
            return None

    if voiced < min_phrase_sec * samplerate:
        return None
    return np.concatenate(phrase).astype(np.float32)


def record_phrase(max_sec: float = 8.0, silence_sec: float = 1.5,
                  energy_threshold: float = 800, min_phrase_sec: float = 0.3,
                  wait_sec: float | None = None, device=None):
    """Record one phrase from the robot's microphone (see segment_phrase).

    Returns float32 mono audio at 16 kHz in [-1, 1] — the format the ``vlms``
    Whisper server takes — or None when nobody spoke.
    """
    import queue
    q: queue.Queue = queue.Queue()
    wait_sec = max_sec if wait_sec is None else wait_sec
    # Hard stop in wall-clock time too, in case the device stalls and blocks
    # stop arriving.
    deadline_sec = wait_sec + max_sec + 2.0

    def callback(indata, frames, time_info, status):
        q.put(indata[:, 0].copy())

    def blocks():
        import time
        from robot_agent.core.run_control import cancel_requested, end_dialog_requested
        end = time.monotonic() + deadline_sec
        while time.monotonic() < end:
            if cancel_requested() or end_dialog_requested() or choice_made():   # Cancel / End Q&A / a click
                return
            try:
                yield q.get(timeout=0.5)
            except queue.Empty:
                continue

    with sd.InputStream(samplerate=MIC_SAMPLERATE, channels=1, dtype='float32',
                        blocksize=_MIC_BLOCK, device=device, callback=callback):
        return segment_phrase(blocks(), MIC_SAMPLERATE, max_sec=max_sec,
                              silence_sec=silence_sec, energy_threshold=energy_threshold,
                              min_phrase_sec=min_phrase_sec, wait_sec=wait_sec)


def _with_vocabulary(prompt, lang):
    """`prompt` plus the ENV's place / room names in `lang` (ROBOT_AGENT_STT_HINT=1; default off: `prompt` unchanged)."""
    from robot_agent.core.planning import stt_hint
    if not stt_hint.enabled():
        return prompt
    try:
        from robot_agent.skill_configs import ENV
        return stt_hint.merge(prompt, stt_hint.vocabulary(dict(ENV), lang or 'en', stt_hint.max_chars())) or prompt
    except Exception:                              # a hint is never worth a failed transcription
        return prompt


_STT_LANG = threading.local()


def last_stt_language() -> str:
    """The language of the last `speech_to_text` of this thread ('ko'), '' when unknown."""
    return getattr(_STT_LANG, 'value', '') or ''


def _too_short(text: str, min_letters: int = 6) -> bool:
    """A phrase with too few letters to tell its language from ('네', 'okay'): Whisper guesses those badly."""
    return sum(ch.isalnum() for ch in (text or '')) < min_letters


def speech_to_text(audio, lang: str | None = None, prompt: str | None = None,
                   mime: str = 'audio/wav', stt: str | None = None, auto: bool = False,
                   candidates: list | None = None) -> str:
    """Transcribe audio with Whisper.

    `audio` is robot-mic float32 samples (16 kHz), or the bytes of a recording
    (the dashboard's webm; `mime` says which). The server is the type 'stt'
    connection or the `stt` card (`stt` names one). A robot with AI cards has no other server: without
    the card it is CardNotConfigured ("add card stt in the AI panel"). Only a robot that declares no cards still has the
    legacy ``vlms`` TCP server (samples only).

    `lang` pins Whisper's language ('ko', 'en', ...) instead of letting it
    guess from a few seconds of audio, which it gets wrong on short answers;
    `prompt` lists words to expect. Returns the transcript stripped, '' when
    nothing was recognised.

    `auto` (detect the user's language): Whisper hears the phrase unpinned and says which language it was; that language is
    taken when it is one of `candidates` (None = any) AND the phrase is long enough to tell (`_too_short`); otherwise the
    phrase is transcribed again pinned to `lang` (the language in use). `last_stt_language()` then gives the language.
    """
    _STT_LANG.value = lang or ''
    from robot_agent.state import current
    dm = current().dm
    stt_client = dm.stt_client(stt) if hasattr(dm, 'stt_client') else None
    if stt_client is not None:
        prompt = _with_vocabulary(prompt, lang)
        if auto:
            text = stt_client.transcribe(audio, lang=None, prompt=prompt, mime=mime)
            heard = (getattr(stt_client, 'last_language', '') or '').lower()
            if heard and (not candidates or heard in candidates) and not _too_short(text):
                _STT_LANG.value = heard
                return text
            if lang:                     # not sure, or not a language the robot talks in: the language in use decides
                text = stt_client.transcribe(audio, lang=lang, prompt=prompt, mime=mime)
        else:
            text = stt_client.transcribe(audio, lang=lang, prompt=prompt, mime=mime)
            if not lang:
                _STT_LANG.value = (getattr(stt_client, 'last_language', '') or '').lower()
        dropped = getattr(stt_client, 'last_dropped', '')
        if dropped:                      # noise Whisper turned into words
            from robot_agent.skills import log_data
            log_data({'msg': f'whisper: ignored {dropped[:60]!r} (noise / repetition)'})
        return text
    if getattr(dm, 'cards_on', False):                   # cards: no TCP microphone server stands in for the card
        from robot_agent.core.ai_cards import CardNotConfigured
        raise CardNotConfigured("AI card 'stt' is not configured: add card stt in the AI panel")
    if isinstance(audio, (bytes, bytearray)):
        raise RuntimeError("no 'stt' connection to transcribe a recording — add one in the Connection panel")
    client = dm.get_client('vlms')
    if client is None:
        raise RuntimeError("TCP connect 'vlms' not registered — add it in the Connection panel")
    req = {'audio_obj': np.asarray(audio, dtype=np.float32), 'detector': 'audio'}
    if lang:
        req['language'] = lang       # forwarded to whisper.transcribe()
    res = client.send(req)
    if isinstance(res, dict):
        res = res.get('text', '')
    return str(res or '').strip()


def _cancelled() -> bool:
    """Has the current run been asked to stop (so a wait that starts now would never be released)?"""
    from robot_agent.core.run_control import cancel_requested
    return cancel_requested()


_LISTEN_PENDING: dict[str, dict] = {}
_LISTEN_LOCK = threading.Lock()

# How fast the dashboard voices conversation lines (SpeechSynthesisUtterance.rate, 1.0 = the browser's normal).
# A robot package sets it per skill call from its own config (kcare: HRI_CONFIGS.speech_rate); say_to_user and
# listen_dashboard put it in their speak / listen events. Per thread: each run executes in its own thread.
_SPEECH_RATE = threading.local()


def set_speech_rate(rate) -> None:
    """Rate for the following speak / listen events of this thread (None = the browser's default)."""
    _SPEECH_RATE.value = float(rate) if rate else None


def speech_rate():
    return getattr(_SPEECH_RATE, 'value', None)


def listen_dashboard(prompt: str | None = None, lang: str = 'ko', max_sec: float = 8.0,
                     timeout: float = 30.0, mode: str = 'voice', capture: str = 'browser',
                     hint: str | None = None, silence_sec: float = 1.5, stt: str | None = None,
                     audio_out: list | None = None, earcon: float = 0.0, rate: float | None = None,
                     auto: bool = False, candidates: list | None = None, info_out: dict | None = None):
    """Have the dashboard capture one spoken phrase with the browser mic.

    Emits a ``listen`` event over the running agent's WebSocket; the dashboard
    says `prompt` (if any), listens, and posts the transcript to
    ``/agent/listen/{id}``. Blocks until then or `timeout`.

    Returns the transcript, or None when nobody answered in time. Raises when
    there is no dashboard run to ask, or when the browser reports a real
    failure (microphone blocked, recognition unsupported) — re-asking would not
    help with either.

    `mode` 'text' asks the dashboard for a typed answer instead of the mic;
    the answer comes back through the same endpoint.

    `capture` picks who turns speech into text: 'browser' (the browser's own
    recogniser — Google's in Chrome) or 'whisper': the browser only records the
    phrase and posts the audio to ``/agent/listen/{id}/audio``, where
    `transcribe_listen_audio` runs it through the 'stt' connection (`stt`
    names one) with `lang` and `hint` (Whisper's prompt — words to expect).
    With `audio_out` (a list), that recording is appended to it as
    ``(bytes, mime)`` — to keep it for replays; nothing when none was posted.
    `earcon` (volume, 0 = off): the dashboard plays the "your turn" tone before the mic opens and the "got it"
    tone once a phrase was taken (see `earcon`).
    `rate`: how fast the browser says `prompt` (default `speech_rate()`).
    `auto` / `candidates` (capture 'whisper'): detect the user's language (see `speech_to_text`; `lang` is the language in
    use); `info_out`, a dict, then gets ``language`` — the language of the phrase ('' when unknown).
    """
    import uuid
    from robot_agent.skills import has_emitter, log_data
    if not has_emitter():
        raise RuntimeError("source='dashboard' needs a run started from the dashboard's "
                           "Agent panel — use source='robot' from the CLI or /skill")
    req_id = uuid.uuid4().hex[:12]
    slot = {'event': threading.Event(), 'text': None, 'error': None, 'note': None,
            'lang': lang, 'hint': hint, 'stt': stt, 'keep': audio_out is not None, 'kind': 'listen',
            'auto': bool(auto), 'candidates': list(candidates) if candidates else None}
    with _LISTEN_LOCK:
        _LISTEN_PENDING[req_id] = slot
    try:
        log_data({'listen': {'id': req_id, 'lang': lang, 'max_sec': max_sec,
                             'prompt': prompt or '', 'mode': mode,
                             'capture': capture if mode == 'voice' else 'browser',
                             'silence_sec': silence_sec, 'earcon': float(earcon or 0),
                             **({'rate': r} if (r := rate or speech_rate()) else {})}})
        if _cancelled():
            slot['error'] = 'cancelled'           # the Stop came before this listen existed: nothing will release it
        else:
            slot['event'].wait(timeout)
    finally:
        with _LISTEN_LOCK:
            _LISTEN_PENDING.pop(req_id, None)
    if audio_out is not None and slot.get('audio'):
        audio_out.append(slot['audio'])
    if info_out is not None:
        info_out['language'] = slot.get('detected') or ''
    if slot['error']:
        raise RuntimeError(f'dashboard microphone: {slot["error"]}')
    text = (slot['text'] or '').strip() or None
    if text is None and mode == 'voice':
        # Say why in the Execution panel: no answer at all (timeout) vs the
        # browser's own account (mic opened? sound heard? recogniser code).
        why = slot['note'] or ('no reply from the dashboard within '
                               f'{timeout:.0f} s' if not slot['event'].is_set() else 'empty transcript')
        log_data({'msg': f'dashboard mic: nothing recognised — {why}'})
    elif text and slot['note']:
        log_data({'msg': f'dashboard mic: {slot["note"]}'})   # e.g. interim text used
    return text


def transcribe_listen_audio(req_id: str, data: bytes, mime: str = 'audio/webm',
                            note: str | None = None):
    """The dashboard's recording for a pending listen with capture='whisper':
    transcribe it and deliver the text. Returns the transcript ('' for none),
    or None when nothing is waiting under that id."""
    with _LISTEN_LOCK:
        slot = _LISTEN_PENDING.get(req_id)
    if slot is None:
        return None
    text, error = '', None
    if data and slot.get('keep'):
        slot['audio'] = (bytes(data), mime)
    if data:
        t0 = time.time()
        try:
            text = speech_to_text(data, lang=slot.get('lang'), prompt=slot.get('hint'),
                                  mime=mime, stt=slot.get('stt'), auto=bool(slot.get('auto')),
                                  candidates=slot.get('candidates'))
            slot['detected'] = last_stt_language() if slot.get('auto') else ''
            note = f'whisper {time.time() - t0:.1f}s, {len(data) // 1024} KB'
        except Exception as e:                       # server down / bad audio
            error = f'whisper: {e}'
    return text if submit_transcript(req_id, text, error, note) else None


def submit_transcript(req_id: str, text: str, error: str | None = None,
                      note: str | None = None) -> bool:
    """Deliver the dashboard's answer to a waiting listen_dashboard() call.
    False when nothing is waiting under that id (timed out, or unknown)."""
    with _LISTEN_LOCK:
        slot = _LISTEN_PENDING.get(req_id)
    if slot is None:
        return False
    if slot.get('kind') == 'choose':
        if error is None and (text or '').strip() not in slot['options']:
            return False                         # not one of the options shown
        slot['text'], slot['error'], slot['note'] = (text or '').strip(), error, note
        slot['event'].set()
        if error is None:
            _CHOICE_MADE.set()                   # the robot mic stops (record_phrase)
            _end_listens('chosen on screen')     # and so does a dashboard listen
        return True
    slot['text'], slot['error'], slot['note'] = text, error, note
    slot['event'].set()
    return True


# ── On-screen choice: ask's options as buttons once the robot did not understand ──
# kcare `ask` (screen_choice, default on) opens one after the first failed attempt; the dashboard shows the
# options as buttons until a click, the spoken answer or the end of the ask. A click answers through
# POST /agent/listen/<id> (submit_transcript) and stops the listen in progress, robot mic or browser.
_CHOICE_MADE = threading.Event()


def choice_made() -> bool:
    return _CHOICE_MADE.is_set()


def choose_open(options, prompt: str = '') -> str | None:
    """Show `options` as buttons on the dashboard running this skill; its id, or None without a dashboard run."""
    import uuid
    from robot_agent.skills import has_emitter, log_data
    if not has_emitter():
        return None
    req_id = uuid.uuid4().hex[:12]
    slot = {'event': threading.Event(), 'text': None, 'error': None, 'note': None,
            'kind': 'choose', 'options': [str(o) for o in options]}
    with _LISTEN_LOCK:
        _LISTEN_PENDING[req_id] = slot
    _CHOICE_MADE.clear()
    log_data({'choose': {'id': req_id, 'options': slot['options'], 'prompt': prompt or ''}})
    return req_id


def choose_result(req_id: str | None, wait: float = 0.0) -> str | None:
    """The option clicked for `req_id` (waiting up to `wait` s), else None."""
    with _LISTEN_LOCK:
        slot = _LISTEN_PENDING.get(req_id) if req_id else None
    if slot is None:
        return None
    if wait > 0:
        slot['event'].wait(wait)
    if not slot['event'].is_set() or slot['error']:
        return None
    return slot['text'] or None


def choose_close(req_id: str | None) -> None:
    """Take the buttons off the dashboard."""
    if not req_id:
        return
    with _LISTEN_LOCK:
        _LISTEN_PENDING.pop(req_id, None)
    _CHOICE_MADE.clear()
    try:
        from robot_agent.skills import has_emitter, log_data
        if has_emitter():
            log_data({'choose_close': req_id})
    except Exception:
        pass


def cancel_pending_listens() -> int:
    """Release every skill blocked on the dashboard microphone. Returns how many.

    Called when a run is cancelled: ``listen_dashboard`` would otherwise keep
    the plan alive until its timeout, waiting for an answer nobody is going to
    give. The waiter sees ``error='cancelled'`` and raises, which the HRI skill
    reports as a failed step.
    """
    with _LISTEN_LOCK:
        slots = list(_LISTEN_PENDING.values())
    for slot in slots:
        slot['error'] = 'cancelled'
        slot['event'].set()
    return len(slots)


def end_pending_listens() -> int:
    """Answer every pending dashboard listen with nothing ("End Q&A"): the
    skill gets no answer at once and sees run_control.end_dialog_requested().
    Speak waits (say_to_user wait=True) are left alone. Returns how many."""
    return _end_listens('ended from the dashboard (End Q&A)')


def _end_listens(note: str) -> int:
    with _LISTEN_LOCK:
        slots = [s for s in _LISTEN_PENDING.values() if s.get('kind') == 'listen']
    for slot in slots:
        slot['text'], slot['note'] = '', note
        slot['event'].set()
    return len(slots)


def say_to_user(text: str, lang: str = 'ko', source: str = 'robot', wait: bool | None = None,
                rate: float | None = None) -> None:
    """Say a line as part of a conversation, and return once it has been said.

    source='robot' plays it on the robot speaker, blocking, so a following
    listen does not record the robot's own voice. It speaks even while skill
    TTS is muted: that mute exists to stop skills narrating over the plan
    announcer, and a question is not narration. source='dashboard' sends it to
    the browser, which voices it in order before any listen queued after it;
    with `wait` it also blocks until the browser reports the line spoken
    (POST /agent/listen/<speak_id>) — so the next step does not start under
    it — at most a length-based timeout, and not past a cancel. `wait=False`
    on the robot speaker plays the line in the background. None (default) keeps
    each side's usual behaviour: robot blocks, dashboard does not.
    `rate`: how fast the browser says it (default `speech_rate()`; the robot speaker ignores it).
    """
    if source == 'dashboard':
        from robot_agent.skills import has_emitter, log_data
        if has_emitter():
            rate = rate or speech_rate()
            extra = {'speak_rate': float(rate)} if rate else {}
            if not wait:
                log_data({'speak': text, 'speak_lang': lang, **extra})
                return
            import uuid
            req_id = uuid.uuid4().hex[:12]
            slot = {'event': threading.Event(), 'text': None, 'error': None, 'note': None,
                    'lang': lang, 'hint': None, 'stt': None}
            with _LISTEN_LOCK:
                _LISTEN_PENDING[req_id] = slot
            try:
                log_data({'speak': text, 'speak_lang': lang, 'speak_id': req_id, **extra})
                if _cancelled():
                    return                          # the Stop came before this wait existed
                # ~6 characters a second in speech (times the rate), plus slack for the queue ahead of it.
                slot['event'].wait(5.0 + len(text) / (6.0 * min(1.0, float(rate or 1.0))) + 5.0)
            finally:
                with _LISTEN_LOCK:
                    _LISTEN_PENDING.pop(req_id, None)
            return
        print(f'[say_to_user] no dashboard run attached; using the robot speaker: {text}')
    text2voice(text, lang=lang, run_thread=(wait is False), force=True)


# ---------------------------------------------------------------------------
# Skill plumbing
# ---------------------------------------------------------------------------

def exception_handler(func):
    """Turn any exception into the ``{'isdone': False, 'msg': ...}`` skill contract.

    Every skill entry point is wrapped with this so a raised exception becomes a
    failed step the planner can react to, instead of killing the request. The
    traceback is logged, and echoed back to the caller only when
    ``ROBOT_AGENT_DEBUG_RESPONSE`` is on.
    """
    import logging, traceback as _tb
    _logger = logging.getLogger('robot_agent.skill')

    def wrapper(*args, **kwargs):
        try:
            return func(*args, **kwargs)
        except Exception as e:
            tb = _tb.format_exc()
            _logger.error(f'Exception in {func.__name__}: {e}\n{tb}')
            result = {'isdone': False, 'msg': f"'Exception in {func.__name__}': {e}"}
            try:
                from robot_agent.logging_config import debug_response_enabled
                if debug_response_enabled():
                    result['func'] = func.__name__
                    result['traceback'] = tb
            except Exception:
                pass
            return result
    return wrapper


def refine_inputs(inputs):
    """Parse a skill's ``inputs`` string into a params dict.

    ``"x=1, y=2"`` → ``{'x': 1, 'y': 2}``; anything without ``=`` becomes
    ``{'inputs': <value>}``.

    Args:
        inputs: Input string (or a bare number) to parse.

    Returns:
        dict: Parsed input dictionary.
    """
    if isinstance(inputs, (int, float)):
        return {'inputs': inputs}

    if len(inputs.strip()) == 0:
        return {}
    if '=' not in inputs:
        return {'inputs': evaluate(inputs, recursive=False)}
    return parse_kwargs(inputs)


# ---------------------------------------------------------------------------
# Angle conversion
# ---------------------------------------------------------------------------

def quaternion2deg(qx, qy, qz, qw):
    """Quaternion → (roll, pitch, yaw) in degrees."""
    # Roll (x-axis rotation)
    sinr_cosp = 2 * (qw * qx + qy * qz)
    cosr_cosp = 1 - 2 * (qx * qx + qy * qy)
    roll = math.atan2(sinr_cosp, cosr_cosp)

    # Pitch (y-axis rotation)
    sinp = 2 * (qw * qy - qz * qx)
    if abs(sinp) >= 1:
        pitch = math.copysign(math.pi / 2, sinp)  # 90 degrees if out of range
    else:
        pitch = math.asin(sinp)

    # Yaw (z-axis rotation)
    siny_cosp = 2 * (qw * qz + qx * qy)
    cosy_cosp = 1 - 2 * (qy * qy + qz * qz)
    yaw = math.atan2(siny_cosp, cosy_cosp)

    return math.degrees(roll), math.degrees(pitch), math.degrees(yaw)


def deg2quaternion(roll_deg, pitch_deg, yaw_deg):
    """(roll, pitch, yaw) in degrees → quaternion (qx, qy, qz, qw)."""
    roll = math.radians(roll_deg)
    pitch = math.radians(pitch_deg)
    yaw = math.radians(yaw_deg)

    cy, sy = math.cos(yaw * 0.5), math.sin(yaw * 0.5)
    cp, sp = math.cos(pitch * 0.5), math.sin(pitch * 0.5)
    cr, sr = math.cos(roll * 0.5), math.sin(roll * 0.5)

    qw = cr * cp * cy + sr * sp * sy
    qx = sr * cp * cy - cr * sp * sy
    qy = cr * sp * cy + sr * cp * sy
    qz = cr * cp * sy - sr * sp * cy

    return qx, qy, qz, qw
