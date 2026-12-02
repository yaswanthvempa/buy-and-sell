const menuButton = document.querySelector(".menu-toggle");
const primaryNavigation = document.querySelector("#primary-nav");

if (menuButton && primaryNavigation) {
    menuButton.addEventListener("click", () => {
        const isOpen = primaryNavigation.classList.toggle("is-open");
        menuButton.setAttribute("aria-expanded", String(isOpen));
    });
}

document.querySelectorAll("form[data-confirm]").forEach((form) => {
    form.addEventListener("submit", (event) => {
        if (!window.confirm(form.dataset.confirm)) {
            event.preventDefault();
        }
    });
});
