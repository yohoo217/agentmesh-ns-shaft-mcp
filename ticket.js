try {
  document.body.dataset.theme = localStorage.getItem('agentmesh.theme') || 'dark';
} catch {
  document.body.dataset.theme = 'dark';
}

if (document.body.classList.contains('ticket-embedded')) {
  document.addEventListener('keydown', event => {
    if (event.key === 'Escape') window.parent.postMessage('agentmesh-close-ticket', location.origin);
  });
}
