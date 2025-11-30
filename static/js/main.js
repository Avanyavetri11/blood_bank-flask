document.addEventListener('DOMContentLoaded', () => {
  // Auto close toasts after 3 seconds
  document.querySelectorAll('.toast').forEach(t => {
    setTimeout(() => {
      try {
        bootstrap.Toast.getOrCreateInstance(t).hide();
      } catch(e){}
    }, 3000);
  });
});