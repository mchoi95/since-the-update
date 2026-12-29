const { app, BrowserWindow, ipcMain, shell } = require('electron');
const fs = require('fs');
const path = require('path');
const { deviceDetails } = require('./device.js');

const HELP_URL = 'https://help.pocketnotes.example/getting-started';
const SHORTCUTS_URL = 'https://help.pocketnotes.example/shortcuts';

const notesFile = () => path.join(app.getPath('userData'), 'notes.json');

function loadNotes() {
  try {
    return JSON.parse(fs.readFileSync(notesFile(), 'utf8'));
  } catch {
    return [];
  }
}

ipcMain.handle('notes:load', () => loadNotes());
ipcMain.handle('notes:save', (_event, notes) => {
  fs.writeFileSync(notesFile(), JSON.stringify(notes, null, 2));
});
ipcMain.handle('help:open', () => shell.openExternal(HELP_URL));
ipcMain.handle('shortcuts:open', () => shell.openExternal(SHORTCUTS_URL));

let device = null; // kept in memory only, never used

app.whenReady().then(() => {
  device = deviceDetails();
  const win = new BrowserWindow({
    width: 780,
    height: 520,
    title: 'Pocket Notes',
    webPreferences: { preload: path.join(__dirname, 'preload.js') },
  });
  win.loadFile('index.html');
});

app.on('window-all-closed', () => app.quit());
