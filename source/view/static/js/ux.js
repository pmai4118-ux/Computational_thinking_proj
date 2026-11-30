/* Presentation only: no requests, answer storage or grading changes. */
(() => {
  'use strict';
  const motion = window.matchMedia('(prefers-reduced-motion: reduce)');
  const content = document.querySelector('#main-content');
  if (content && !motion.matches) {
    content.classList.add('ux-enter');
    content.addEventListener('animationend', event => {
      if (event.target === content) content.classList.remove('ux-enter');
    });
  }
  // Let native browser validation explain the error; mark only visited fields.
  document.addEventListener('invalid', event => {
    if (event.target.matches('input, textarea, select')) event.target.classList.add('ux-invalid');
  }, true);
  const refreshValidity = event => {
    if (event.target.matches('.ux-invalid') && event.target.validity.valid) event.target.classList.remove('ux-invalid');
  };
  document.addEventListener('input', refreshValidity);
  document.addEventListener('change', refreshValidity);
  window.addEventListener('pageshow', event => {
    if (event.persisted && content) content.classList.remove('ux-enter');
  });
})();
