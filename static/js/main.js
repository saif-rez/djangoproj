// MediCare — scripts du Front Office (chargé par base.html avec "defer")

document.addEventListener('DOMContentLoaded', function () {

    // ---------- 1. Menu hamburger (écrans < 992px) ----------
    var toggle = document.querySelector('.nav-toggle');
    var nav = document.getElementById('main-nav');

    if (toggle && nav) {
        function setOpen(open) {
            nav.classList.toggle('is-open', open);
            toggle.setAttribute('aria-expanded', open ? 'true' : 'false');
            toggle.setAttribute('aria-label', open ? 'Fermer le menu' : 'Ouvrir le menu');
        }

        toggle.addEventListener('click', function () {
            setOpen(!nav.classList.contains('is-open'));
        });

        // Ferme le menu après un clic sur un lien (ancres de la page)
        nav.querySelectorAll('a').forEach(function (link) {
            link.addEventListener('click', function () { setOpen(false); });
        });

        // Ferme le menu si on repasse en affichage large
        window.addEventListener('resize', function () {
            if (window.innerWidth >= 992) { setOpen(false); }
        });
    }

    // ---------- 2. Images manquantes : afficher le fond de secours ----------
    // Une image introuvable est masquée ; le conteneur .media garde
    // sa couleur de fond, la page ne paraît donc pas cassée.
    document.querySelectorAll('.media img').forEach(function (img) {
        function markBroken() { img.classList.add('is-broken'); }

        if (img.complete && img.naturalWidth === 0) {
            markBroken();               // erreur survenue avant ce script
        } else {
            img.addEventListener('error', markBroken);
        }
    });

    // ---------- 3. Prise de RDV : afficher les créneaux dès le choix ----------
    // Sans JavaScript, le bouton « Voir les créneaux » reste visible :
    // la page fonctionne dans les deux cas (amélioration progressive).
    document.querySelectorAll('form[data-autosubmit]').forEach(function (form) {
        form.querySelectorAll('.js-hide').forEach(function (el) { el.hidden = true; });

        form.addEventListener('change', function () {
            var doctor = form.querySelector('[name="doctor"]');
            var day = form.querySelector('[name="day"]');
            if (doctor && doctor.value && day && day.value) {
                form.submit();
            }
        });
    });
});
