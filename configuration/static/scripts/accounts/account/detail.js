document.addEventListener("DOMContentLoaded", () => {
    const copyButtons = document.querySelectorAll("[data-copy-btn]");
    const shareButtons = document.querySelectorAll("[data-share-btn]");
    const copyStatus = document.querySelector("[data-copy-status]");

    copyButtons.forEach((button) => {
        button.addEventListener("click", async () => {
            const text = button.dataset.copy;
            if (!text) return;

            try {
                await navigator.clipboard.writeText(text);
                button.classList.add("copied");
                button.innerHTML = `
                    <span class="material-symbols-rounded" aria-hidden="true">check</span>
                    Copied!
                `;

                if (copyStatus) {
                    copyStatus.textContent = "Copied to clipboard";
                }

                setTimeout(() => {
                    button.classList.remove("copied");
                    button.innerHTML = `
                        <span class="material-symbols-rounded" aria-hidden="true">alternate_email</span>
                        ${text}
                        <span class="material-symbols-rounded opacity-60" aria-hidden="true">content_copy</span>
                    `;
                }, 2000);
            } catch (err) {
                console.error("Failed to copy:", err);
                if (copyStatus) {
                    copyStatus.textContent = "Failed to copy";
                }
            }
        });
    });

    shareButtons.forEach((button) => {
        button.addEventListener("click", async () => {
            if (navigator.share) {
                try {
                    await navigator.share({
                        title: document.title,
                        url: window.location.href,
                    });
                } catch (err) {
                    if (err.name !== "AbortError") {
                        console.error("Share failed:", err);
                    }
                }
            } else {
                navigator.clipboard.writeText(window.location.href);
                button.innerHTML = `
                    <span class="material-symbols-rounded" aria-hidden="true">check</span>
                    Link copied!
                `;
                setTimeout(() => {
                    button.innerHTML = `
                        <span class="material-symbols-rounded" aria-hidden="true">share</span>
                        Share profile
                    `;
                }, 2000);
            }
        });
    });

    const timelineItems = document.querySelectorAll(".timeline-item");
    if (timelineItems.length) {
        const observer = new IntersectionObserver((entries) => {
            entries.forEach((entry) => {
                if (entry.isIntersecting) {
                    entry.target.style.opacity = "1";
                    entry.target.style.transform = "translateX(0)";
                }
            });
        }, { threshold: 0.3 });

        timelineItems.forEach((item, index) => {
            item.style.opacity = "0";
            item.style.transform = "translateX(-20px)";
            item.style.transition = `opacity 0.5s ease ${index * 0.1}s, transform 0.5s ease ${index * 0.1}s`;
            observer.observe(item);
        });
    }
});