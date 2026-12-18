try {
  document.body.dataset.theme = localStorage.getItem('agentmesh.theme') || 'dark';
} catch {
  document.body.dataset.theme = 'dark';
}
