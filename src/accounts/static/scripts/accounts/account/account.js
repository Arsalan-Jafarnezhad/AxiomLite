/* Accounts dashboard enhancements. The page remains fully usable without JS. */
document.addEventListener("DOMContentLoaded", () => {
    const counters = document.querySelectorAll("[data-count-up]");

    if (!counters.length) {
        return;
    }

    const prefersReducedMotion = window.matchMedia(
        "(prefers-reduced-motion: reduce)",
    ).matches;

    counters.forEach((counter) => {
        const target = Number.parseInt(counter.dataset.countUp ?? "", 10);

        if (!Number.isFinite(target) || target < 0) {
            return;
        }

        const formatter = new Intl.NumberFormat();
        const render = (value) => {
            counter.textContent = formatter.format(value);
        };

        if (prefersReducedMotion || target === 0) {
            render(target);
            return;
        }

        const duration = 520;
        const startTime = performance.now();

        const animate = (now) => {
            const progress = Math.min((now - startTime) / duration, 1);
            const eased = 1 - (1 - progress) ** 3;
            render(Math.round(target * eased));

            if (progress < 1) {
                window.requestAnimationFrame(animate);
            }
        };

        window.requestAnimationFrame(animate);
    });
});
