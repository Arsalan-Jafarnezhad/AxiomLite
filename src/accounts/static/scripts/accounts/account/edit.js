document.addEventListener("DOMContentLoaded", () => {
    const form = document.getElementById("account-edit-form");
    const avatarInput = form?.querySelector('input[type="file"][name="avatar"]');
    const avatarImage = document.querySelector("[data-avatar-image]");
    const avatarFallback = document.querySelector("[data-avatar-fallback]");
    const submitButton = document.getElementById("account-save-button");

    if (avatarInput && avatarImage) {
        avatarInput.addEventListener("change", () => {
            const [file] = avatarInput.files || [];
            if (!file) {
                return;
            }

            if (!file.type.startsWith("image/")) {
                avatarInput.value = "";
                return;
            }

            const previewUrl = URL.createObjectURL(file);
            const previousUrl = avatarImage.dataset.objectUrl;
            if (previousUrl) {
                URL.revokeObjectURL(previousUrl);
            }

            avatarImage.src = previewUrl;
            avatarImage.dataset.objectUrl = previewUrl;
            avatarImage.classList.remove("hidden");
            avatarFallback?.classList.add("hidden");
        });
    }

    form?.addEventListener("submit", () => {
        if (!submitButton) {
            return;
        }

        submitButton.disabled = true;
        submitButton.classList.add("loading");
        const label = submitButton.querySelector("[data-submit-label]");
        if (label) {
            label.textContent = "Saving changes...";
        }
    });

    window.addEventListener("pageshow", () => {
        if (!submitButton) {
            return;
        }

        submitButton.disabled = false;
        submitButton.classList.remove("loading");
        const label = submitButton.querySelector("[data-submit-label]");
        if (label) {
            label.textContent = "Save changes";
        }
    });
});
