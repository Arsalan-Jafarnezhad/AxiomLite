document.addEventListener("DOMContentLoaded", () => {
    const statValues = document.querySelectorAll(".stat-value[data-count]");
    const prefersReducedMotion = window.matchMedia(
        "(prefers-reduced-motion: reduce)",
    ).matches;

    if (statValues.length && !prefersReducedMotion) {
        const animateCount = (element) => {
            const target = parseInt(element.dataset.count, 10);
            const duration = 1500;
            const startTime = performance.now();

            const update = (currentTime) => {
                const elapsed = currentTime - startTime;
                const progress = Math.min(elapsed / duration, 1);
                const eased = 1 - Math.pow(1 - progress, 3);
                const current = Math.floor(target * eased);
                element.textContent = current.toLocaleString();

                if (progress < 1) {
                    requestAnimationFrame(update);
                }
            };

            const observer = new IntersectionObserver((entries) => {
                entries.forEach((entry) => {
                    if (entry.isIntersecting) {
                        requestAnimationFrame(update);
                        observer.unobserve(entry.target);
                    }
                });
            }, { threshold: 0.5 });

            observer.observe(element);
        };

        statValues.forEach(animateCount);
    } else {
        statValues.forEach((el) => {
            el.textContent = parseInt(el.dataset.count, 10).toLocaleString();
        });
    }

    const badges = document.querySelectorAll(".badge-pop");
    if (badges.length && !prefersReducedMotion) {
        badges.forEach((badge, index) => {
            badge.style.animationDelay = `${index * 0.1}s`;
        });
    }
});