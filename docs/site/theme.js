// The site has two looks. The default is the spaceship one; a link ending in
// ?theme=mower shows the mower version. Loaded in <head>, so the choice is made
// before the page is drawn. Without JavaScript every page shows the default.
(function () {
  if (new URLSearchParams(location.search).get('theme') !== 'mower') return;
  var root = document.documentElement;
  root.dataset.theme = 'mower';
  document.addEventListener('DOMContentLoaded', function () {
    if (root.dataset.mowerTitle) document.title = root.dataset.mowerTitle;
    // Keep the theme while moving between the pages. Links marked data-plain
    // lead back to the default on purpose.
    document.querySelectorAll('a[href]:not([data-plain])').forEach(function (link) {
      var page = /^([\w-]+\.html)(#.*)?$/.exec(link.getAttribute('href'));
      if (page) link.setAttribute('href', page[1] + '?theme=mower' + (page[2] || ''));
    });
  });
})();
