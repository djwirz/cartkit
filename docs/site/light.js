// The Night / Day button. The page follows the device's light or dark setting until the
// button is clicked, then keeps that choice. Loaded in <head>, so the light is set before
// the page is drawn. Only looks with night colours react to <html data-light>.
(function () {
  var root = document.documentElement;
  var dark = window.matchMedia('(prefers-color-scheme: dark)');
  var choice = null;
  try { choice = localStorage.getItem('light'); } catch (e) { /* storage is off */ }

  function night() { return choice ? choice === 'night' : dark.matches; }
  function show() {
    root.dataset.light = night() ? 'night' : 'day';
    var button = document.querySelector('button.light');
    if (button) button.textContent = night() ? '\u2600 Day' : '\u263E Night';
  }

  show();
  dark.addEventListener('change', show);
  document.addEventListener('DOMContentLoaded', function () {
    var button = document.querySelector('button.light');
    if (!button) return;
    button.hidden = false;
    show();
    button.addEventListener('click', function () {
      choice = night() ? 'day' : 'night';
      try { localStorage.setItem('light', choice); } catch (e) { /* kept for this page only */ }
      show();
    });
  });
})();
