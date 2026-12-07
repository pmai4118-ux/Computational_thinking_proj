/* Subtle, non-blocking Web Audio feedback with persistent mute control. */
(() => {
  'use strict';

  const SOUND_KEY = 'interviewus.sound';
  const root = document.documentElement;
  let audioCtx = null;
  let enabled = true;

  try {
    const saved = localStorage.getItem(SOUND_KEY);
    if (saved === 'off') enabled = false;
  } catch {
    /* Storage may be unavailable; keep session default. */
  }

  function getContext() {
    if (!enabled) return null;
    if (typeof window === 'undefined') return null;
    const Ctor = window.AudioContext || window.webkitAudioContext;
    if (!Ctor) return null;
    if (!audioCtx) {
      try {
        audioCtx = new Ctor();
      } catch {
        return null;
      }
    }
    if (audioCtx.state === 'suspended' && typeof audioCtx.resume === 'function') {
      audioCtx.resume().catch(() => {});
    }
    return audioCtx;
  }

  function playTone({
    freqStart,
    freqEnd = freqStart,
    duration = 0.09,
    delay = 0,
    type = 'sine',
    gain = 0.14,
  }) {
    const ctx = getContext();
    if (!ctx) return;
    try {
      const now = ctx.currentTime + delay;
      const osc = ctx.createOscillator();
      const amp = ctx.createGain();
      osc.type = type;
      osc.frequency.setValueAtTime(freqStart, now);
      if (freqEnd !== freqStart) {
        osc.frequency.exponentialRampToValueAtTime(Math.max(40, freqEnd), now + duration);
      }
      amp.gain.setValueAtTime(0.0001, now);
      amp.gain.linearRampToValueAtTime(gain, now + 0.012);
      amp.gain.exponentialRampToValueAtTime(0.0001, now + duration);
      osc.connect(amp);
      amp.connect(ctx.destination);
      osc.start(now);
      osc.stop(now + duration + 0.015);
    } catch {
      /* Ignore audio errors when context is blocked or unavailable. */
    }
  }

  function playTick() {
    playTone({ freqStart: 520, freqEnd: 660, duration: 0.075, type: 'triangle', gain: 0.12 });
  }

  function playCelebrate() {
    playTone({ freqStart: 523.25, duration: 0.14, delay: 0, type: 'sine', gain: 0.13 });
    playTone({ freqStart: 659.25, duration: 0.16, delay: 0.085, type: 'sine', gain: 0.14 });
    playTone({ freqStart: 783.99, duration: 0.24, delay: 0.17, type: 'sine', gain: 0.15 });
  }

  function playSend() {
    playTone({ freqStart: 420, freqEnd: 560, duration: 0.08, type: 'sine', gain: 0.11 });
  }

  function playNotify() {
    playTone({ freqStart: 587.33, duration: 0.18, type: 'sine', gain: 0.12 });
  }

  function playSoftError() {
    playTone({ freqStart: 190, freqEnd: 135, duration: 0.11, type: 'triangle', gain: 0.14 });
  }

  function syncButtons() {
    const key = enabled ? 'settings.sound_toggle_to_off' : 'settings.sound_toggle_to_on';
    const isEn = root.lang === 'en';
    const fallback = enabled
      ? (isEn ? 'Mute feedback sounds' : 'Tắt âm thanh phản hồi')
      : (isEn ? 'Enable feedback sounds' : 'Bật âm thanh phản hồi');
    const translated = window.__I18N__?.t?.(key);
    const label = translated && translated !== key ? translated : fallback;

    document.querySelectorAll('[data-sound-toggle]').forEach((button) => {
      button.dataset.soundState = enabled ? 'on' : 'off';
      if (button.getAttribute('role') === 'switch') {
        button.setAttribute('aria-checked', String(enabled));
        button.removeAttribute('aria-pressed');
      } else {
        button.setAttribute('aria-pressed', String(enabled));
      }
      button.setAttribute('data-i18n-aria-label', key);
      button.setAttribute('data-i18n-title', key);
      button.setAttribute('aria-label', label);
      button.setAttribute('title', label);
    });

    document.querySelectorAll('[data-sound-mode]').forEach((button) => {
      const isMatch = (button.dataset.soundMode === 'on') === enabled;
      button.setAttribute('aria-pressed', String(isMatch));
      button.classList.toggle('is-active', isMatch);
    });
  }

  function setEnabled(next, { persist = false, chime = false } = {}) {
    enabled = Boolean(next);
    if (persist) {
      try {
        localStorage.setItem(SOUND_KEY, enabled ? 'on' : 'off');
      } catch {
        /* Optional preference. */
      }
    }
    syncButtons();
    if (enabled && chime) {
      playTick();
    }
  }

  document.addEventListener('DOMContentLoaded', () => {
    syncButtons();
    document.querySelectorAll('[data-sound-toggle]').forEach((button) => {
      button.addEventListener('click', () => {
        setEnabled(!enabled, { persist: true, chime: true });
      });
    });
    document.querySelectorAll('[data-sound-mode]').forEach((button) => {
      button.addEventListener('click', () => {
        const next = button.dataset.soundMode === 'on';
        setEnabled(next, { persist: true, chime: next });
      });
    });
    document.addEventListener('ui:locale-changed', syncButtons);
  });

  window.InterviewSoundFX = Object.freeze({
    isEnabled: () => enabled,
    setEnabled,
    playTick,
    playCelebrate,
    playSend,
    playNotify,
    playSoftError,
  });
})();
