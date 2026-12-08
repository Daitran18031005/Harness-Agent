/* Pure capture/queue state, shared by the browser and deterministic Node tests. */
(function (root) {
  "use strict";
  class VoiceCapture {
    constructor(options) { this.options = options; this.reset(); }
    reset() {
      this.speaking = false; this.noise = 0.005; this.pre = [];
      this.frames = []; this.above = 0; this.silence = 0; this.voiced = 0; this.specIssued = false;
    }
    accept(input, rate, playing = false, allowSpeculation = true) {
      const ms = input.length / rate * 1000;
      let energy = 0;
      for (const value of input) energy += value * value;
      const rms = Math.sqrt(energy / input.length), on = Math.max(0.015, this.noise * 3.5), off = on * 0.6;
      const event = {rms, on};
      const frame = new Float32Array(input);
      if (!this.speaking) {
        if (rms < on && !playing) this.noise = this.noise * 0.98 + rms * 0.02;
        this.pre.push(frame);
        while (this.pre.length * ms > this.options.preRollMs) this.pre.shift();
        this.above = rms > (playing ? on * 1.5 : on) ? this.above + ms : 0;
        if (this.above >= (playing ? this.options.bargeMs : this.options.startMs)) {
          this.speaking = true; this.frames = this.pre; this.pre = [];
          this.voiced = this.above; this.silence = 0; this.specIssued = false;
          event.started = true;
        }
        return event;
      }
      this.frames.push(frame);
      if (rms >= off) this.voiced += ms;
      this.silence = rms < off ? this.silence + ms : 0;
      if (this.specIssued && !this.silence) { this.specIssued = false; event.cancelSpeculation = true; }
      if (allowSpeculation && !this.specIssued && this.silence >= this.options.specMs && this.voiced >= this.options.minSpeechMs) {
        this.specIssued = true; event.speculate = this.frames.slice();
      }
      if (this.silence >= this.options.endSilenceMs) {
        if (this.voiced >= this.options.minSpeechMs) event.utterance = this.frames;
        else event.discarded = true;
        this.speaking = false; this.frames = []; this.above = 0;
        this.voiced = 0; this.silence = 0; this.specIssued = false;
      }
      return event;
    }
  }

  class SerialVoiceQueue {
    constructor(run, hold = () => false) { this.run = run; this.hold = hold; this.generation = 0; this.reset(); }
    reset() { this.generation++; this.pending = []; this.busy = false; }
    enqueue(turn) { this.pending.push(turn); return this.drain(); }
    async drain() {
      if (this.busy || this.hold() || !this.pending.length) return;
      const generation = this.generation;
      this.busy = true;
      // Corrections captured during an in-flight request become one next turn.
      const batch = this.pending.splice(0), first = batch[0];
      const turn = {...first, frames: batch.flatMap(t => t.frames), draft: batch.length === 1 ? first.draft : null};
      try { await this.run(turn); }
      finally {
        if (generation === this.generation) { this.busy = false; this.drain(); }
      }
    }
  }
  if (typeof module !== "undefined" && module.exports) module.exports = {VoiceCapture, SerialVoiceQueue};
  else Object.assign(root, {VoiceCapture, SerialVoiceQueue});
})(typeof globalThis !== "undefined" ? globalThis : window);
