mergeInto(LibraryManager.library, {
  TngRpgReady: function () {
    if (!window.__tngRpgListener) {
      window.__tngRpgListener = function (event) {
        var data = event.data;
        if (event.source !== window.parent || event.origin !== window.location.origin || !data || data.channel !== 'tng-rpg-unity-v1' || data.type !== 'context') return;
        if (typeof data.token !== 'string' || data.token.indexOf('rpg_') !== 0) return;
        SendMessage('TngRpgBridge', 'ReceiveContext', JSON.stringify(data));
      };
      window.addEventListener('message', window.__tngRpgListener);
    }
    if (window.parent !== window) window.parent.postMessage({channel:'tng-rpg-unity-v1',type:'ready'}, window.location.origin);
  },
  TngRpgChanged: function () {
    if (window.parent !== window) window.parent.postMessage({channel:'tng-rpg-unity-v1',type:'state_changed'}, window.location.origin);
  }
});
