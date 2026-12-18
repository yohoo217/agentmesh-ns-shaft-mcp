const collection = document.querySelector('#ticket-collection');
let tickets = [...collection.querySelectorAll('.ticket')];
const project = document.querySelector('#project-filter');
const tool = document.querySelector('#tool-filter');
const search = document.querySelector('#task-search');
const read = key => { try { return localStorage.getItem(key); } catch { return null; } };
const save = (key, value) => { try { localStorage.setItem(key, value); } catch {} };
const lanes = [['todo', '待開始'], ['progress', '進行中'], ['attention', '待你處理'], ['done', '已完成']];
let layout = read('agentmesh.layout') || 'board';
function filter() {
  let visible = 0;
  const query = search.value.trim().toLocaleLowerCase();
  for (const ticket of tickets) {
    const wrongProject = project.value && ticket.dataset.project !== project.value;
    const sourceTools = (ticket.dataset.tools || 'unassigned').split(' ');
    const wrongTool = tool.value && !sourceTools.includes(tool.value);
    const wrongSearch = query && !ticket.textContent.toLocaleLowerCase().includes(query);
    ticket.hidden = !!(wrongProject || wrongTool || wrongSearch);
    if (!ticket.hidden) visible++;
  }
  for (const lane of collection.querySelectorAll('.board-column')) {
    const count = [...lane.querySelectorAll('.ticket')].filter(t => !t.hidden).length;
    lane.querySelector('.column-count').textContent = count;
    lane.querySelector('.column-empty').hidden = count !== 0;
  }
  document.querySelector('#filter-empty').hidden = visible > 0;
  save('agentmesh.project', project.value);
  save('agentmesh.sourceTool', tool.value);
  save('agentmesh.search', search.value);
}
function render(value) {
  layout = ['board', 'table', 'list'].includes(value) ? value : 'board';
  document.body.dataset.layout = layout;
  collection.replaceChildren();
  if (layout === 'board') {
    const visibleLanes = collection.dataset.view === 'trash' ? [['trash', '回收筒']] : lanes;
    for (const [key, title] of visibleLanes) {
      const column = document.createElement('section');
      column.className = 'board-column';
      column.dataset.lane = key;
      const heading = document.createElement('h3');
      heading.textContent = title + ' ';
      const count = document.createElement('span');
      count.className = 'column-count';
      heading.append(count);
      column.append(heading, ...tickets.filter(t => t.dataset.lane === key));
      const empty = document.createElement('p');
      empty.className = 'column-empty';
      empty.textContent = '目前沒有任務';
      column.append(empty);
      collection.append(column);
    }
  } else {
    collection.append(...tickets);
  }
  for (const ticket of tickets) ticket.querySelector('.ticket-details').open = layout === 'list';
  for (const button of document.querySelectorAll('[data-layout]')) {
    button.setAttribute('aria-pressed', String(button.dataset.layout === layout));
  }
  filter();
  save('agentmesh.layout', layout);
}
for (const button of document.querySelectorAll('button[data-layout]')) button.addEventListener('click', () => render(button.dataset.layout));
project.value = read('agentmesh.project') || '';
if (project.selectedIndex < 0) project.value = '';
tool.value = read('agentmesh.sourceTool') || '';
if (tool.selectedIndex < 0) tool.value = '';
search.value = read('agentmesh.search') || '';
project.addEventListener('change', filter);
tool.addEventListener('change', filter);
search.addEventListener('input', filter);
const drawer = document.querySelector('#ticket-drawer');
const drawerFrame = document.querySelector('#ticket-drawer-frame');
const fullPage = document.querySelector('#ticket-full-page');
let openedFrom;
collection.addEventListener('click', event => {
  if (event.defaultPrevented || event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
  const link = event.target.closest('a[href^="/ticket?"]');
  if (!link || typeof drawer.showModal !== 'function') return;
  event.preventDefault();
  openedFrom = link;
  fullPage.href = link.href;
  const view = new URL(link.href);
  view.searchParams.set('panel', '1');
  drawerFrame.src = view.href;
  drawer.showModal();
});
document.querySelector('#close-ticket-drawer').addEventListener('click', () => drawer.close());
drawer.addEventListener('click', event => {
  if (event.target === drawer && event.clientX < drawer.getBoundingClientRect().left) drawer.close();
});
window.addEventListener('message', event => {
  if (drawer.open && event.origin === location.origin && event.source === drawerFrame.contentWindow &&
      event.data === 'agentmesh-close-ticket') drawer.close();
});
drawer.addEventListener('close', async () => {
  const href = openedFrom?.href;
  drawerFrame.removeAttribute('src');
  openedFrom?.focus();
  try {
    const response = await fetch(location.pathname + location.search, {cache: 'no-store'});
    if (!response.ok || drawer.open) return;
    const page = new DOMParser().parseFromString(await response.text(), 'text/html');
    const updated = page.querySelector('#ticket-collection');
    if (!updated) return;
    tickets = [...updated.querySelectorAll('.ticket')];
    document.querySelector('.filters').replaceChildren(...page.querySelector('.filters').children);
    render(layout);
    const trigger = [...collection.querySelectorAll('.tickethead a, .next a')].find(link => link.href === href && !link.closest('.ticket').hidden);
    if (document.activeElement === document.body) (trigger || project).focus({preventScroll: true});
  } catch {
    // Leave the current cards in place if the local server is unavailable.
  }
});
document.body.dataset.theme = read('agentmesh.theme') || 'dark';
document.querySelector('#theme-toggle').addEventListener('click', () => {
  document.body.dataset.theme = document.body.dataset.theme === 'dark' ? 'light' : 'dark';
  save('agentmesh.theme', document.body.dataset.theme);
});
render(layout);
setInterval(() => {
  if (!drawer.open && document.visibilityState === 'visible' && !document.activeElement.matches('input,textarea,select,button') && !document.querySelector('details[open]')) location.reload();
}, 10000);
