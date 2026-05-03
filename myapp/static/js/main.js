document.addEventListener('DOMContentLoaded', () => {
    const currentPath = window.location.pathname;
    const navLinks = document.querySelectorAll('.navbar-nav .nav-link');

    navLinks.forEach((link) => {
        if (link.href.includes(currentPath)) {
            link.classList.add('active');
        }
    });

    const cards = document.querySelectorAll('.card');
    const revealObserver = new IntersectionObserver((entries, observer) => {
        entries.forEach((entry) => {
            if (entry.isIntersecting) {
                entry.target.classList.add('card-visible');
                observer.unobserve(entry.target);
            }
        });
    }, {
        threshold: 0.15,
    });

    cards.forEach((card) => {
        card.classList.add('card-hidden');
        revealObserver.observe(card);
    });

    const supportButtons = document.querySelectorAll('.btn-outline-primary');
    supportButtons.forEach((button) => {
        button.addEventListener('click', (event) => {
            event.preventDefault();
            showToast('Support feature is coming soon. We are here to help!');
        });
    });
});

function showToast(message) {
    const toast = document.createElement('div');
    toast.className = 'toast-message';
    toast.textContent = message;
    const container = document.body;
    container.appendChild(toast);

    requestAnimationFrame(() => {
        toast.classList.add('toast-visible');
    });

    setTimeout(() => {
        toast.classList.remove('toast-visible');
        toast.addEventListener('transitionend', () => toast.remove(), { once: true });
    }, 3000);
}
