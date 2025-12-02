document.addEventListener('DOMContentLoaded', () => {
  document.querySelectorAll('.toast').forEach(t => {
    setTimeout(() => {
      try { bootstrap.Toast.getOrCreateInstance(t).hide(); } catch(e){}
    }, 3000);
  });
});