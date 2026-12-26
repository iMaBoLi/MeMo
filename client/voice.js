"use strict";

// Records the microphone and hands over one WAV (base64) per spoken sentence.
const SILENCE_SECONDS = 0.65;
const MIN_SPEECH_SECONDS = 0.3;
const MAX_SECONDS = 20;
const PRE_ROLL_BLOCKS = 8; // keeps the start of the first word
const WAV_RATE = 16000;

class VoiceRecorder {
  constructor(onSentence, isMuted, onLevel) {
    this.onSentence = onSentence;
    this.onLevel = onLevel;
    this.isMuted = isMuted;
    this.stopped = false;
    this.noise = 0.005;
    this.reset();
  }

  reset() {
    this.blocks = [];
    this.speech = 0;
    this.silence = 0;
  }

  async start() {
    const stream = await navigator.mediaDevices.getUserMedia({
      audio: { echoCancellation: true, noiseSuppression: true },
    });
    this.stream = stream;
    if (this.stopped) return this.stop();
    this.context = new AudioContext();
    await this.context.audioWorklet.addModule("capture.js");
    if (this.stopped) return this.stop();
    const node = new AudioWorkletNode(this.context, "capture");
    node.port.onmessage = (event) => this.add(event.data);
    this.context.createMediaStreamSource(stream).connect(node);
  }

  stop() {
    this.stopped = true;
    this.stream?.getTracks().forEach((track) => track.stop());
    if (this.context?.state !== "closed") this.context?.close();
    this.reset();
  }

  add(block) {
    if (this.stopped) return;
    if (this.isMuted()) return this.reset();
    const seconds = block.length / this.context.sampleRate;
    const level = Math.sqrt(block.reduce((sum, x) => sum + x * x, 0) / block.length);
    this.onLevel(level);
    const loud = level > Math.max(0.015, this.noise * 3);
    this.blocks.push(block);
    if (loud) {
      this.speech += seconds;
      this.silence = 0;
    } else if (this.speech) {
      this.silence += seconds;
    } else {
      this.noise = 0.95 * this.noise + 0.05 * level;
      if (this.blocks.length > PRE_ROLL_BLOCKS) this.blocks.shift();
      return;
    }
    const total = (this.blocks.length * block.length) / this.context.sampleRate;
    if (this.silence >= SILENCE_SECONDS || total >= MAX_SECONDS) {
      if (this.speech >= MIN_SPEECH_SECONDS) {
        this.onSentence(encodeWav(this.blocks, this.context.sampleRate));
      }
      this.reset();
    }
  }
}

// Downsample to 16 kHz and encode as 16-bit mono WAV in base64.
function encodeWav(blocks, rate) {
  const input = blocks.flatMap((block) => Array.from(block));
  const step = rate / WAV_RATE;
  const count = Math.floor(input.length / step);
  const view = new DataView(new ArrayBuffer(44 + count * 2));
  const text = (offset, value) =>
    [...value].forEach((char, i) => view.setUint8(offset + i, char.charCodeAt(0)));
  text(0, "RIFF");
  view.setUint32(4, 36 + count * 2, true);
  text(8, "WAVEfmt ");
  view.setUint32(16, 16, true);
  view.setUint16(20, 1, true); // PCM
  view.setUint16(22, 1, true); // mono
  view.setUint32(24, WAV_RATE, true);
  view.setUint32(28, WAV_RATE * 2, true);
  view.setUint16(32, 2, true);
  view.setUint16(34, 16, true);
  text(36, "data");
  view.setUint32(40, count * 2, true);
  for (let i = 0; i < count; i++) {
    const start = Math.floor(i * step);
    const end = Math.max(start + 1, Math.floor((i + 1) * step));
    let sum = 0;
    for (let j = start; j < end; j++) sum += input[j];
    const sample = Math.max(-1, Math.min(1, sum / (end - start)));
    view.setInt16(44 + i * 2, sample * 0x7fff, true);
  }
  const bytes = new Uint8Array(view.buffer);
  let binary = "";
  for (let i = 0; i < bytes.length; i += 0x8000) {
    binary += String.fromCharCode(...bytes.subarray(i, i + 0x8000));
  }
  return btoa(binary);
}
