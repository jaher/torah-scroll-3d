/**
 * Hebrew Voice Reader using Web Speech API (SpeechSynthesis) with:
 * - Automatic Hebrew voice selection (he-IL / he)
 * - Clear on-screen fallback banner if no Hebrew voice is installed in the browser
 * - Synchronized word & verse highlighting on the parchment (uses utterance `onboundary`
 *   when supported by the browser voice, plus an automatic word-timing estimator fallback so
 *   word-by-word highlighting & silver Yad pointer tracking ALWAYS work smoothly!)
 * - Play / Pause, speed control, Read Parsha, Read Selection, and Voice On/Off toggle.
 */

export class TorahVoiceReader {
  constructor(layout, callbacks) {
    this.layout = layout;
    this.onWordHighlight = callbacks.onWordHighlight || (() => {});
    this.onStateChange = callbacks.onStateChange || (() => {});
    this.onVoiceStatus = callbacks.onVoiceStatus || (() => {});

    this.synth = "speechSynthesis" in window ? window.speechSynthesis : null;
    this.hebrewVoice = null;
    this.hasHebrewVoice = false;

    this.voiceEnabled = true;
    this.rate = 0.9;
    this.isPlaying = false;
    this.isPaused = false;

    this.queueStartIdx = 0;
    this.queueEndIdx = 0;
    this.currentVerseIdx = 0;
    this.currentWordIdx = 0;

    this._wordTimer = null;
    this._boundaryFired = false;
    this._utteranceId = 0;

    this._initVoices();
  }

  _initVoices() {
    if (!this.synth) {
      this.hasHebrewVoice = false;
      this.onVoiceStatus(false, "Web Speech API is not supported in this browser — visual guided reading is active.");
      return;
    }

    const detect = () => {
      const voices = this.synth.getVoices() || [];
      // Prefer explicit he-IL / Hebrew voice
      const he = voices.find((v) => /^he(-|_|$)/i.test(v.lang))
        || voices.find((v) => /hebrew|עברית|carmit|asaf|hila|avri/i.test(v.name));
      this.hebrewVoice = he || null;
      this.hasHebrewVoice = Boolean(this.hebrewVoice);
      if (this.hasHebrewVoice) {
        this.onVoiceStatus(true, `Hebrew voice ready: ${this.hebrewVoice.name} (${this.hebrewVoice.lang})`);
      } else {
        this.onVoiceStatus(
          false,
          "No Hebrew voice — visual Yad reading active"
        );
      }
    };

    detect();
    if (typeof this.synth.addEventListener === "function") {
      this.synth.addEventListener("voiceschanged", detect);
    } else {
      this.synth.onvoiceschanged = detect;
    }
  }

  setVoiceEnabled(enabled) {
    this.voiceEnabled = Boolean(enabled);
    if (!this.voiceEnabled && this.synth) {
      this.synth.cancel();
    } else if (this.voiceEnabled && this.isPlaying && !this.isPaused) {
      // Resume audio cleanly on current verse
      this._speakCurrentVerse();
    }
    this.onStateChange(this.getState());
  }

  setRate(rate) {
    this.rate = Math.max(0.55, Math.min(1.6, Number(rate) || 0.9));
    if (this.isPlaying && !this.isPaused) {
      this._speakCurrentVerse();
    }
    this.onStateChange(this.getState());
  }

  setPosition(globalVerseIdx) {
    const maxV = this.layout.allVerses.length - 1;
    this.currentVerseIdx = Math.max(0, Math.min(maxV, globalVerseIdx));
    this.currentWordIdx = 0;
    const vr = this.layout.allVerses[this.currentVerseIdx];
    this.onWordHighlight(vr, 0);
  }

  /** Start reading from startVerseIdx through endVerseIdx (inclusive). */
  startRange(startVerseIdx, endVerseIdx) {
    this.stop(false);
    const maxV = this.layout.allVerses.length - 1;
    this.queueStartIdx = Math.max(0, Math.min(maxV, startVerseIdx));
    this.queueEndIdx = Math.max(this.queueStartIdx, Math.min(maxV, endVerseIdx));
    this.currentVerseIdx = this.queueStartIdx;
    this.currentWordIdx = 0;
    this.isPlaying = true;
    this.isPaused = false;
    this.onStateChange(this.getState());
    this._speakCurrentVerse();
  }

  readCurrentParsha(fromVerseIdx = null) {
    const refIdx = fromVerseIdx !== null ? fromVerseIdx : this.currentVerseIdx;
    const vr = this.layout.allVerses[refIdx] || this.layout.allVerses[0];
    const parsha = this.layout.parshiyot[vr.parshaIdx];
    if (!parsha) return;
    // Start at selected verse if it's already inside the parsha, else start of parsha
    const startIdx = refIdx >= parsha.startGlobalVerseIdx && refIdx <= parsha.endGlobalVerseIdx
      ? refIdx
      : parsha.startGlobalVerseIdx;
    this.startRange(startIdx, parsha.endGlobalVerseIdx);
  }

  readSelection(startVerseIdx, endVerseIdx = null) {
    const end = endVerseIdx !== null ? endVerseIdx : startVerseIdx;
    this.startRange(startVerseIdx, end);
  }

  togglePlayPause() {
    if (!this.isPlaying) {
      // Begin reading from current verse through end of current parsha
      this.readCurrentParsha(this.currentVerseIdx);
      return;
    }

    if (this.isPaused) {
      this.isPaused = false;
      this.onStateChange(this.getState());
      this._speakCurrentVerse();
    } else {
      this.isPaused = true;
      this._clearTimers();
      if (this.synth) this.synth.cancel();
      this.onStateChange(this.getState());
    }
  }

  stop(notify = true) {
    this._utteranceId += 1;
    this._clearTimers();
    if (this.synth) this.synth.cancel();
    this.isPlaying = false;
    this.isPaused = false;
    if (notify) this.onStateChange(this.getState());
  }

  getState() {
    return {
      isPlaying: this.isPlaying,
      isPaused: this.isPaused,
      voiceEnabled: this.voiceEnabled,
      hasHebrewVoice: this.hasHebrewVoice,
      rate: this.rate,
      currentVerseIdx: this.currentVerseIdx,
      currentWordIdx: this.currentWordIdx,
    };
  }

  _clearTimers() {
    if (this._wordTimer) {
      clearInterval(this._wordTimer);
      this._wordTimer = null;
    }
  }

  _speakCurrentVerse() {
    this._clearTimers();
    if (!this.isPlaying || this.isPaused) return;
    if (this.currentVerseIdx > this.queueEndIdx) {
      this.stop(true);
      return;
    }

    const vr = this.layout.allVerses[this.currentVerseIdx];
    if (!vr) {
      this.stop(true);
      return;
    }

    const myId = ++this._utteranceId;
    this.currentWordIdx = 0;
    this._boundaryFired = false;
    this.onWordHighlight(vr, 0);

    // Precompute char offsets of every word in vr.text for exact `onboundary` matching
    const wordStarts = [];
    let pos = 0;
    for (let i = 0; i < vr.words.length; i++) {
      wordStarts.push(pos);
      pos += vr.words[i].length + 1;
    }

    const canSpeak = this.synth && this.voiceEnabled && this.hasHebrewVoice;

    // Estimated per-word duration (ms) for graceful fallback when voice is off, missing, or omits onboundary
    const msPerWord = Math.round(460 / this.rate);

    if (canSpeak) {
      this.synth.cancel();
      const utt = new SpeechSynthesisUtterance(vr.text);
      utt.lang = this.hebrewVoice?.lang || "he-IL";
      if (this.hebrewVoice) utt.voice = this.hebrewVoice;
      utt.rate = this.rate;

      utt.onboundary = (ev) => {
        if (myId !== this._utteranceId || !this.isPlaying || this.isPaused) return;
        if (ev.name === "word" || typeof ev.charIndex === "number") {
          this._boundaryFired = true;
          let wi = 0;
          for (let i = wordStarts.length - 1; i >= 0; i--) {
            if (ev.charIndex >= wordStarts[i]) {
              wi = i;
              break;
            }
          }
          if (wi !== this.currentWordIdx) {
            this.currentWordIdx = wi;
            this.onWordHighlight(vr, wi);
          }
        }
      };

      utt.onend = () => {
        if (myId !== this._utteranceId || !this.isPlaying || this.isPaused) return;
        this._clearTimers();
        this.currentVerseIdx += 1;
        this._speakCurrentVerse();
      };

      utt.onerror = () => {
        if (myId !== this._utteranceId || !this.isPlaying || this.isPaused) return;
        this._clearTimers();
        // Fall back smoothly to timed visual reading
        this._runTimedVerse(vr, myId, msPerWord);
      };

      this.synth.speak(utt);

      // Gentle fallback word highlighter in case browser voice doesn't fire `onboundary`
      let estWord = 0;
      this._wordTimer = setInterval(() => {
        if (myId !== this._utteranceId || !this.isPlaying || this.isPaused) {
          this._clearTimers();
          return;
        }
        if (this._boundaryFired) return;
        if (estWord + 1 < vr.words.length) {
          estWord += 1;
          this.currentWordIdx = estWord;
          this.onWordHighlight(vr, estWord);
        }
      }, msPerWord);
    } else {
      // Visual-only guided reading (when voice toggled off OR browser lacks Hebrew TTS voice)
      this._runTimedVerse(vr, myId, msPerWord);
    }
  }

  _runTimedVerse(vr, myId, msPerWord) {
    this._clearTimers();
    let wi = this.currentWordIdx;
    this._wordTimer = setInterval(() => {
      if (myId !== this._utteranceId || !this.isPlaying || this.isPaused) {
        this._clearTimers();
        return;
      }
      wi += 1;
      if (wi >= vr.words.length) {
        this._clearTimers();
        this.currentVerseIdx += 1;
        this._speakCurrentVerse();
      } else {
        this.currentWordIdx = wi;
        this.onWordHighlight(vr, wi);
      }
    }, msPerWord);
  }
}
