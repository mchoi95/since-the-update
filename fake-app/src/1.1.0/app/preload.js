const { contextBridge, ipcRenderer } = require('electron');

contextBridge.exposeInMainWorld('pocket', {
  load: () => ipcRenderer.invoke('notes:load'),
  save: (notes) => ipcRenderer.invoke('notes:save', notes),
  shortcuts: () => ipcRenderer.invoke('shortcuts:open'),
  help: () => ipcRenderer.invoke('help:open'),
});
