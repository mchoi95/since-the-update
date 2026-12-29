const list = document.querySelector('#notes');
const input = document.querySelector('#new-note');
const search = document.querySelector('#search');
let notes = [];

function draw() {
  list.replaceChildren(...notes.map((note, i) => {
    if (!note.text.toLowerCase().includes(search.value.toLowerCase())) return '';
    const li = document.createElement('li');
    li.textContent = note.text;
    const del = document.createElement('button');
    del.textContent = 'Delete';
    del.onclick = () => { notes.splice(i, 1); commit(); };
    li.append(' ', del);
    return li;
  }));
}

function commit() {
  window.pocket.save(notes);
  draw();
}

document.querySelector('#add').onsubmit = (event) => {
  event.preventDefault();
  if (!input.value.trim()) return;
  notes.unshift({ text: input.value.trim(), created: Date.now() });
  input.value = '';
  commit();
};
search.oninput = draw;
document.querySelector('#shortcuts').onclick = () => window.pocket.shortcuts();
document.querySelector('#help').onclick = () => window.pocket.help();

window.pocket.load().then((saved) => { notes = saved; draw(); });
