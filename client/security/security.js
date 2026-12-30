(function () {
  window.plugins = window.plugins || {};
  window.plugins.security = {
    setup: function () {
      $('.editEnable').hide();
      $('#security').text('Read-only wiki');
    },
    canEdit: function () { return false; }
  };
})();
