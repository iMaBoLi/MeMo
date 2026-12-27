"use strict";

// The living core: a canvas that shows what MeMo is doing.

const ORB_LOOKS = {
  off: { color: "--muted", speed: 0.15, wobble: 0.02 },
  asleep: { color: "--accent", speed: 0.25, wobble: 0.03 },
  idle: { color: "--accent", speed: 0.55, wobble: 0.05 },
  hearing: { color: "--accent", speed: 1.5, wobble: 0.08, ripples: true },
  transcribing: { color: "--info", speed: 2.2, wobble: 0.06, arc: true },
  working: { color: "--accent", speed: 2.6, wobble: 0.1, orbit: true },
  loading: { color: "--accent", speed: 1.6, wobble: 0.06, orbit: true },
  waiting: { color: "--warn", speed: 0.9, wobble: 0.05, ripples: true },
  success: { color: "--ok", speed: 1.2, wobble: 0.07, ripples: true },
  error: { color: "--danger", speed: 0.5, wobble: 0.12 },
};

class Orb {
  constructor(canvas) {
    this.canvas = canvas;
    this.pen = canvas.getContext("2d");
    this.mode = "idle";
    this.level = 0;
    this.heard = 0; // the level, smoothed
    this.phase = 0;
    this.last = 0;
    this.still = window.matchMedia("(prefers-reduced-motion: reduce)");
    requestAnimationFrame((now) => this.frame(now));
  }

  set(mode, level = 0) {
    this.mode = mode in ORB_LOOKS ? mode : "idle";
    this.level = Math.min(1, level * 12);
  }

  color(name) {
    return getComputedStyle(document.body).getPropertyValue(name).trim() || "#7c6cff";
  }

  blob(radius, wobble, turn, alpha, color) {
    const { pen } = this;
    const middle = this.size / 2;
    pen.beginPath();
    for (let i = 0; i <= 90; i += 1) {
      const angle = (i / 90) * Math.PI * 2;
      const push = Math.sin(angle * 3 + turn) * 0.6 + Math.sin(angle * 5 - turn * 1.4) * 0.4;
      const r = radius * (1 + push * wobble);
      pen[i ? "lineTo" : "moveTo"](middle + Math.cos(angle) * r, middle + Math.sin(angle) * r);
    }
    pen.globalAlpha = alpha;
    pen.fillStyle = color;
    pen.fill();
  }

  frame(now) {
    requestAnimationFrame((next) => this.frame(next));
    // Hidden or small changes: half the frame rate is plenty.
    if (now - this.last < 30 || !this.canvas.offsetParent) return;
    if (document.body.classList.contains("hidden-window")) return;
    const passed = Math.min(0.1, (now - this.last) / 1000);
    this.last = now;
    const look = ORB_LOOKS[this.mode];
    const scale = window.devicePixelRatio || 1;
    const size = this.canvas.clientWidth;
    if (this.canvas.width !== Math.round(size * scale)) {
      this.canvas.width = this.canvas.height = Math.round(size * scale);
    }
    this.size = size;
    const { pen } = this;
    pen.setTransform(scale, 0, 0, scale, 0, 0);
    pen.clearRect(0, 0, size, size);
    this.heard += (this.level - this.heard) * 0.3;
    if (!this.still.matches) this.phase += passed * look.speed;
    const color = this.color(look.color);
    const middle = size / 2;
    const radius = size * (0.27 + this.heard * 0.07);
    const wobble = look.wobble + this.heard * 0.09;

    if (look.ripples) {
      for (let i = 0; i < 3; i += 1) {
        const at = (this.phase * 0.5 + i / 3) % 1;
        pen.beginPath();
        pen.arc(middle, middle, Math.min(size / 2 - 2, radius * (1.1 + at * 0.7)), 0, Math.PI * 2);
        pen.globalAlpha = (1 - at) * 0.35;
        pen.strokeStyle = color;
        pen.lineWidth = 2;
        pen.stroke();
      }
    }
    this.blob(radius * 1.42, wobble * 1.6, this.phase * 1.3, 0.12, color);
    this.blob(radius * 1.2, wobble * 1.3, -this.phase * 1.7 + 2, 0.24, color);
    this.blob(radius, wobble, this.phase * 2.2 + 4, 1, color);
    const shine = pen.createRadialGradient(
      middle - radius * 0.35, middle - radius * 0.4, 0, middle, middle, radius);
    shine.addColorStop(0, "#ffffffa0");
    shine.addColorStop(1, "#ffffff00");
    this.blob(radius, wobble, this.phase * 2.2 + 4, 1, shine);

    pen.globalAlpha = 1;
    pen.fillStyle = color;
    pen.strokeStyle = color;
    if (look.orbit) {
      for (let i = 0; i < 6; i += 1) {
        const angle = this.phase * (i % 2 ? 0.9 : -0.6) + (i * Math.PI) / 3;
        const far = Math.min(size * 0.47, radius * (1.55 + (i % 3) * 0.1));
        pen.beginPath();
        pen.arc(middle + Math.cos(angle) * far, middle + Math.sin(angle) * far,
          Math.max(1.5, size * 0.012), 0, Math.PI * 2);
        pen.fill();
      }
    }
    if (look.arc) {
      pen.lineWidth = Math.max(2, size * 0.018);
      pen.lineCap = "round";
      pen.beginPath();
      pen.arc(middle, middle, Math.min(size * 0.46, radius * 1.6), this.phase * 2, this.phase * 2 + 2);
      pen.stroke();
    }
    pen.globalAlpha = 1;
  }
}
