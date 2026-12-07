"""Real run of the language and speech layer on fakes (no ROS, no server, no network, no microphone).

Usage: PYTHONPATH=<this repo> python docs/explain/tools/language_speech_demo.py
Each case prints a PREDICTION (written from reading the code before the first run), the RESULT and a match flag.
Used by docs/explain/34_language_and_speech.md.
"""
import sys
import types

from robot_agent import utils
from robot_agent.connect import stt as stt_mod
from robot_agent.core import tts
from robot_agent.core.planning import language, langdata, speech, stt_hint
from robot_agent.core.planning.assist_loop import AssistLoop, Places
from robot_agent.core.planning.understand import LLMBudget

RESULTS = []


def show(title, prediction, result, first=None):
    """Print one case: what we expected, what happened, and whether they agree.
    `first` is a first prediction that the first run proved wrong; `prediction` is then the corrected one."""
    ok = str(prediction) == str(result)
    RESULTS.append(first is None and ok)                 # a corrected case does not count as right first time
    wrong = f"\n  first prediction (WRONG, kept for honesty): {first}" if first is not None else ""
    print(f"\n[{title}]{wrong}\n  prediction: {prediction}\n  result:     {result}\n  match:      {'yes' if ok else 'NO'}")


# ---------------------------------------------------------------- 1. language packs are data
def case_packs():
    """Which languages have a pack, and how much each one declares."""
    langs = langdata.languages()
    show("1a languages with a pack", "('en', 'ja', 'ko', 'vi', 'zh')", langs)
    keys = {lg: sorted(langdata.get(lg)) for lg in ("ko", "vi")}
    print("  ko pack keys:", keys["ko"])
    print("  vi pack keys:", keys["vi"])
    show("1b a pack with no 'script' block (vi) is still a translate target", "True", "vi" in language.LANGS)
    show("1c a code with no pack file (fr)", "({}, False)", (langdata.get("fr"), "fr" in language.LANGS))


# ---------------------------------------------------------------- 2. "is this text already in language X?"
def case_localized():
    """The pack decides by script (ko) or by the share of marked letters (vi)."""
    rows = [("ko", "컵을 가져와 주세요"), ("ko", "bring me the cup"), ("ko", "컵 cup 가져와"),
            ("vi", "mang cốc đến phòng khách"), ("vi", "bring me the cup"), ("fr", "apporte la tasse")]
    pred = "[True, False, False, True, False, True]"
    got = [language.localized(t, lg) for lg, t in rows]
    show("2 localized(text, lang)", pred, got)


# ---------------------------------------------------------------- 3. transcript cleaning
def case_clean():
    """Whisper's habits over silence: known phrases and repetition loops are dropped."""
    halluc = sorted(langdata.grammar_all("asr_hallucinations"))
    print("  hallucination phrases in the packs:", len(halluc))
    sample = halluc[0] if halluc else ""
    got = [stt_mod.clean_transcript(t) for t in (sample, "아 아 아 아 아 아 아 네", "bring me the cup", "  ")]
    show("3 clean_transcript", "['', '', 'bring me the cup', '']", got)


# ---------------------------------------------------------------- 4. WhisperClient on a fake HTTP session
class FakeReply:
    """What requests.post returns: status, json body."""
    status_code = 200
    ok = True

    def __init__(self, body):
        self.body = body

    def raise_for_status(self):
        pass

    def json(self):
        return self.body


def case_whisper():
    """The client sends language and prompt, drops a high-compression segment, remembers the language reported."""
    sent = {}
    client = stt_mod.WhisperClient("http://stt.invalid", model="m")

    def post(url, data=None, files=None, timeout=None, **kw):
        sent.update(url=url, form=dict(data))
        return FakeReply({"language": "ko", "segments": [
            {"text": " 물 주세요", "compression_ratio": 1.2},
            {"text": " 아 아 아 아 아", "compression_ratio": 3.1}]})
    client._session.post = post
    text = client.transcribe(b"RIFFfake", lang="ko", prompt="식탁, 서재", mime="audio/wav")
    show("4a transcript keeps the clean segment", "물 주세요", text)
    show("4b language + prompt reach the form", "('ko', '식탁, 서재', 'true')",
         (sent["form"].get("language"), sent["form"].get("prompt"), sent["form"].get("vad_filter")))
    show("4c the language Whisper reported", "ko", client.last_language)


# ---------------------------------------------------------------- 5. two-language input
class TwoLangStt:
    """A fake stt client for a user who speaks Korean and English: unpinned it hears `heard`, pinned it follows the pin."""

    def __init__(self, heard, texts):
        self.heard, self.texts, self.calls = heard, texts, []
        self.last_dropped, self.last_language = "", ""

    def transcribe(self, audio, lang=None, prompt=None, mime="audio/wav", **kw):
        self.calls.append(lang)
        self.last_language = lang or self.heard
        return self.texts[self.last_language]


def run_stt(client, **kw):
    """speech_to_text with the fake client in place of the stt card."""
    dm = types.SimpleNamespace(stt_client=lambda name=None: client)
    import robot_agent.state as state
    state.current = lambda: types.SimpleNamespace(dm=dm)
    text = utils.speech_to_text(b"x", lang="ko", mime="audio/webm", auto=True, candidates=["ko", "en"], **kw)
    return text, utils.last_stt_language(), client.calls


def case_two_languages():
    """auto=True: Whisper hears unpinned, the answer is taken only when it is a candidate and long enough."""
    out = run_stt(TwoLangStt("en", {"en": "please bring me the noodles", "ko": "플리즈 브링"}))
    show("5a clear English in a Korean run", "('please bring me the noodles', 'en', [None])", out)
    out = run_stt(TwoLangStt("en", {"en": "Nay", "ko": "네"}))
    show("5b short phrase: the language in use wins", "('네', 'ko', [None, 'ko'])", out)
    out = run_stt(TwoLangStt("ja", {"ja": "ナマエ ハ ナニ デスカ", "ko": "이름이 뭐예요 정말로"}))
    show("5c a language that is not a candidate", "('이름이 뭐예요 정말로', 'ko', [None, 'ko'])", out)


# ---------------------------------------------------------------- 6. vocabulary hint
def case_hint():
    """The place names of the ENV, in the script of the run's language, become Whisper's prompt."""
    env = {"study_desk@study room": {"aliases": ["서재 책상", "study desk"]}, "mug@kitchen": {"aliases": ["머그컵"]},
           "person_b": {"aliases": ["민호"], "person": "b"}}
    ko = stt_hint.vocabulary(env, "ko")
    en = stt_hint.vocabulary(env, "en")
    show("6a Korean hint (no person, no English alias)", "서재 책상, 머그컵", ko)
    show("6b English hint", "study room, kitchen, study desk, mug", en,
         first="study room, study desk, mug")      # rooms come first, and every room name is a hint word
    show("6c merge keeps the caller's words first", "one two 머그컵", stt_hint.merge("one two", "two, 머그컵"),
         first="one two, 머그컵")                  # the caller's prompt and the new words are joined by a space
    show("6d hint is off unless the variable is set", "(False, 400)", (stt_hint.enabled({}), stt_hint.max_chars({})))


# ---------------------------------------------------------------- 7. the LanguageAdapter with a fake translator
class FakeTranslator:
    """Answers by a table keyed on the last line of the prompt; counts the calls."""

    def __init__(self, table):
        self.table, self.calls = table, 0

    def chat(self, prompt="", **kw):
        self.calls += 1
        return self.table.get(prompt.rsplit("\n", 1)[-1], "UNCLEAR")


KO_PHRASES = {"q_repeat": "다시 말씀해 주시겠어요?", "say_untranslated": "죄송해요, 지금은 말씀드리기 어려워요."}


def make_loop(table, budget=10):
    """An AssistLoop shell with the fields the adapter reads (same shape the repo's tests use)."""
    lp = AssistLoop.__new__(AssistLoop)
    lp.robot = types.SimpleNamespace(i18n=types.SimpleNamespace(phrases={k: {"ko": v} for k, v in KO_PHRASES.items()}))
    lp._env_places = Places({"mug@kitchen": {"aliases": ["mug", "머그컵"]}})
    lp._llm_cfg = {"model": "planner", "url": "http://x.invalid"}
    lp.cfg = {"translate_model": "", "translate_url": None, "input_pivot": "translate"}
    lp._llm_client = FakeTranslator(table)
    lp._llm_unreachable = False
    lp._tr_budget = LLMBudget(budget)
    lp._run_lang = "ko"
    return lp


def case_adapter():
    """IN (hear) and OUT (speak) around an English core, with the call count."""
    tr = {"머그컵을 가져와": "Bring the mug.", "으으 음": "UNCLEAR", "Where shall I put it?": "어디에 둘까요?",
          "I am done.": "I am done."}
    lp = make_loop(tr)
    ad = language.LanguageAdapter(lp)
    h = ad.hear("머그컵을 가져와")
    show("7a Korean in -> English, original kept", "('머그컵을 가져와', 'Bring the mug.', True)", (h.original, h.english, h.trusted))
    ad.hear("머그컵을 가져와")
    show("7b same text again costs no call", "1", lp._llm_client.calls)
    ad.hear("Bring the mug.")
    show("7c an English utterance costs no call", "1", lp._llm_client.calls)
    h = ad.hear("으으 음")
    show("7d noise: UNCLEAR is not trusted", "(False, 'the text is not an understandable sentence')", (h.trusted, h.why))
    out = ad.speak(speech.LocalText("q_repeat"), "ko")
    show("7e the robot's own phrase: pack text, no call", "('다시 말씀해 주시겠어요?', 2)", (out, lp._llm_client.calls))
    out = ad.speak("Where shall I put it?", "ko")
    show("7f free English line: translated once", "('어디에 둘까요?', 3)", (out, lp._llm_client.calls))
    out = ad.speak("Where shall I put it?", "ko")
    show("7g said again: from the cache", "('어디에 둘까요?', 3)", (out, lp._llm_client.calls))
    lp2 = make_loop({"I am done.": "I am done."})            # the translator answers in English: the guard refuses it twice
    ad2 = language.LanguageAdapter(lp2)
    out = ad2.speak("I am done.", "ko")
    show("7h translator answers English: plain pack phrase", "('죄송해요, 지금은 말씀드리기 어려워요.', 2, 1)",
         (out, lp2._llm_client.calls, ad2.fallbacks))
    out = ad2.speak("I am done.", "en")
    show("7i an English run is never translated", "('I am done.', 2)", (out, lp2._llm_client.calls))


# ---------------------------------------------------------------- 8. text to speech
def case_tts():
    """core/tts.py with a fake gTTS module: limits, cache, the error type."""
    calls = []

    class FakeGTTS:
        def __init__(self, text, lang):
            calls.append((text, lang))

        def write_to_fp(self, fp):
            fp.write(b"ID3fake")
    sys.modules["gtts"] = types.SimpleNamespace(gTTS=FakeGTTS)
    tts.synthesize_mp3.cache_clear()
    a = tts.synthesize_mp3("hello", "en")
    tts.synthesize_mp3("hello", "en")
    show("8a mp3 bytes, second call from the cache", "(b'ID3fake', 1)", (a, len(calls)))
    tts.synthesize_mp3("안녕하세요", "KOREAN")
    show("8b language cut to two letters, lower case", "('안녕하세요', 'ko')", calls[-1])
    errs = []
    for text in ("   ", "x" * (tts.MAX_CHARS + 1)):
        try:
            tts.synthesize_mp3(text, "en")
        except tts.TtsError as e:
            errs.append(str(e))
    show("8c empty and too long are refused", "['empty text', 'text longer than 600 characters']", errs)


def main():
    """Run every case, then say how many predictions held."""
    for case in (case_packs, case_localized, case_clean, case_whisper, case_two_languages, case_hint, case_adapter, case_tts):
        case()
    print(f"\npredictions right at the first try: {sum(RESULTS)} of {len(RESULTS)}")


if __name__ == "__main__":
    main()
