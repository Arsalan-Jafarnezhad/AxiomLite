(() => {
    "use strict";

    const root = document.querySelector("[data-profile-root]");
    if (!root) return;

    const copyButton = root.querySelector("[data-copy-profile]");
    const copyLabel = root.querySelector("[data-copy-profile-label]");
    const copyStatus = root.querySelector("[data-copy-profile-status]");

    if (!copyButton || !copyLabel || !copyStatus) return;

    const defaultLabel = copyLabel.textContent.trim();

    async function copyProfileUrl() {
        const profileUrl = window.location.href;

        try {
            if (navigator.clipboard && window.isSecureContext) {
                await navigator.clipboard.writeText(profileUrl);
            } else {
                const temporaryInput = document.createElement("textarea");
                temporaryInput.value = profileUrl;
                temporaryInput.setAttribute("readonly", "");
                temporaryInput.style.position = "absolute";
                temporaryInput.style.left = "-9999px";
                document.body.appendChild(temporaryInput);
                temporaryInput.select();
                const copied = document.execCommand("copy");
                temporaryInput.remove();

                if (!copied) throw new Error("Clipboard copy was not available.");
            }

            copyLabel.textContent = "Link copied";
            copyStatus.textContent = "Profile link copied to clipboard.";
        } catch (error) {
            copyLabel.textContent = "Copy unavailable";
            copyStatus.textContent = "Your browser could not copy the link. Copy the page address from the address bar.";
        }

        copyButton.disabled = true;
        window.setTimeout(() => {
            copyLabel.textContent = defaultLabel;
            copyStatus.textContent = "";
            copyButton.disabled = false;
        }, 2200);
    }

    copyButton.addEventListener("click", copyProfileUrl);
})();
