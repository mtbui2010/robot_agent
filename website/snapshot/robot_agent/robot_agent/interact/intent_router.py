





















































# A control keyword is honoured only in an utterance at most this many words long.
MAX_CONTROL_WORDS = 4

# The words are language-pack data (``dialogue`` block of ``core/planning/lang/<code>.json``), read on use:
#   stop / pause / resume          whole phrases (lowercase). After the polite / vocative fillers around it (``head``) are
#                                  dropped, the utterance must BE the phrase, optionally followed by one of ``tail`` ("stop now",
#                                  "wait a second"). "bus stop", "stop at the door" are therefore not commands.
#   stop_prefix / pause_prefix /   a language whose endings attach to the verb ("멈춰요", "멈춰줘"): a token starting with the
#   resume_prefix, filler_tokens   word is the command; filler_tokens are dropped first. Used only for text in that
#                                  language's script (``script.letters``).
#   negation_words / negation_contains / negation_contains_native    "don't stop" and the like
#   fallback_<intent> / fallback_<intent>_sub    keywords for the LLM kinds (whole-word / substring)
# A language with no pack adds none; with no pack at all there is no keyword command (the LLM and the state decide).
_FALLBACK_KINDS = ((Intent.STATUS, 'status'), (Intent.DROP, 'drop'), (Intent.MODIFY, 'modify'), (Intent.ADD, 'add'))














































































def _control(t: str) -> Optional[tuple[Intent, str]]:
    if not t or len(t.split()) > MAX_CONTROL_WORDS or _negated(t):
        return None
    t = _strip_fillers(t)
    # PAUSE before STOP: "일시정지" holds "정지".
    for intent, key in ((Intent.PAUSE, 'pause'), (Intent.STOP, 'stop'), (Intent.RESUME, 'resume')):
        hit = _match_phrases(t, _dlg(key)) or _match_prefix(t, key + '_prefix')
        if hit:
            return intent, hit
    return None




























    def classify(self, text: str, awaiting: str | None = None, goal: str = '') -> IntentDecision:
        t = normalize(text)
        ctl = _control(t)
        if ctl is not None:
            return IntentDecision(ctl[0], text, 'keyword', 1.0, f'keyword {ctl[1]!r}')
        if awaiting:
            return IntentDecision(Intent.ANSWER, text, 'awaiting', 0.9, f'answer to: {awaiting}')
        if self.llm is not None:
            try:
                out = self._from_llm(self.llm(text, {'goal': goal}), text)
                if out is not None:
                    return out
            except Exception:
                pass
        return keyword_fallback(text)
