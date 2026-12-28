# CLAUDE.md — GestionCabinetMedical

Application web Django de gestion des rendez-vous d'un cabinet médical (Back-Office admin, Front-Office, API REST DRF).
**Référence officielle : [docs/etude_de_cas.md](docs/etude_de_cas.md)** — en respecter toutes les contraintes.

## Environnement
- Windows, VS Code, **PowerShell** (toutes les commandes données doivent être compatibles PowerShell).
- Python 3.11.3, Django 5.2, SQLite.
- Environnement virtuel géré par uv : `C:\Users\Seif Din Rezgui\3A14\.venv` (pyproject.toml dans le dossier parent `3A14`).
- Projet : `C:\Users\Seif Din Rezgui\3A14\GestionCabinetMedical`
- Dépôt : https://github.com/saif-rez/djangoproj.git (branche `main`)
- L'utilisateur lance lui-même `python manage.py runserver`.

## Architecture
- `AUTH_USER_MODEL = 'AccountApp.User'` (User hérite d'AbstractUser, sans champ ajouté).
- `AccountApp` : User, Doctor(User), Patient(User) (héritage multi-tables, lien user_ptr), Specialty.
  - Doctor : `license_number` (6 car., unique, MinLengthValidator), `phone`, `specialties` (M2M → Specialty, related_name `doctors`).
  - Patient : `national_id` (8 chiffres, unique), `phone` (8 chiffres), `birth_date` (validator `validate_past_date`).
- `AppointmentApp` : Appointment (doctor FK, patient FK, related_name `appointments`, reason, prescription PDF, status TextChoices PENDING/CONFIRMED/CANCELLED, duration_minutes, appointment_date, created_at, updated_at). `clean()` impose une date future (à la création ou si la date change). UniqueConstraint `(doctor, appointment_date)`.
- Templates : `templates/` (`DIRS`), statiques à prévoir dans `static/`. Media : `media/` (MEDIA_URL `/media/`).
- Routes front dans `AccountApp/urls.py` (inclus à la racine) : `home`, `login` (/connexion/), `logout` (/deconnexion/, POST uniquement), `register` (/inscription/, patients seulement), `dashboard` (/mon-espace/, redirige selon le rôle : staff → admin, médecin → `doctor_dashboard`, patient → `patient_dashboard`).
- Pages publiques : `specialty_list` (/specialites/), `doctor_list` (/medecins/, filtres GET `specialite` et `q`, pagination 9), `doctor_detail` (/medecins/<pk>/, 404 si inactif). Requêtes communes dans `views.py` : `active_doctors()`, `specialties_with_counts()`, `specialties_with_doctors()`. Templates : `templates/doctors/`, `partials/doctor_card.html`.
- Rendez-vous patient (`AppointmentApp`, préfixe /rendez-vous/) : `appointment_list`, `appointment_create` (GET ?doctor=&day= → créneaux libres, POST → réservation), `appointment_detail`, `appointment_cancel` (GET confirmation / POST), `appointment_prescription` (téléchargement protégé ; /media/ n'est PAS servi publiquement). Règles métier centralisées dans `AppointmentApp/rules.py` (horaires 8h–18h lun–sam, créneaux 30 min, 90 jours max, chevauchements médecin/patient, annulation patient ≥ 24 h avant, statut CANCELLED au lieu de suppression). La UniqueConstraint bloque aussi l'heure exacte d'un RDV annulé.
- Espace médecin (`AppointmentApp/doctor_views.py` + `doctor_urls.py`, préfixe /espace-medecin/rendez-vous/) : `doctor_appointment_list` (filtres GET `periode` a-venir/aujourdhui/passes/tous et `statut`), `doctor_appointment_detail` (infos patient, historique, POST = dépôt ordonnance via `PrescriptionForm` : PDF, signature %PDF-, 5 Mo max, nom de fichier neutre, ancien fichier supprimé), `doctor_appointment_confirm` (POST, `next` vérifié), `doctor_appointment_cancel` (GET confirmation / POST). Règles : confirmer = PENDING (même passé) ; annuler = actif et futur ; ordonnance = CONFIRMED et heure atteinte. `appointment_prescription` : patient OU médecin du RDV.
- `TIME_ZONE = 'Africa/Tunis'` (dates stockées en UTC). Context processor `AccountApp.context_processors.user_roles` → `is_patient` / `is_doctor` dans les templates.
- Prévisualiser sans toucher la vraie base : copier db.sqlite3 dans le scratchpad + `--settings` temporaire.
- Rôles : `AccountApp/roles.py` (`is_doctor`, `is_patient`, `is_admin`, décorateurs `patient_required` / `doctor_required` : anonyme → login, mauvais rôle → 403).
- Formulaires : `AccountApp/forms.py` (`LoginForm`, `PatientSignUpForm` basé sur UserCreationForm). Templates : `templates/accounts/`, `templates/partials/form_field.html`, `templates/403.html`.
- Front : `base.html` + `static/css/style.css` (variables de charte dans `:root`, hamburger < 992px) + `static/js/main.js`.
- Tests : `python manage.py test` (62 tests : AccountApp + AppointmentApp, base de test temporaire, MEDIA_ROOT temporaire).

## Contraintes de l'énoncé à ne jamais casser
- Utiliser `settings.AUTH_USER_MODEL` (modèles) ou `get_user_model()` (ailleurs), jamais `django.contrib.auth.models.User`.
- `national_id` et `license_number` non modifiables après création (`get_readonly_fields()` dans l'admin, et pareil dans les formulaires front).
- Validation de date dans `clean()`, pas de CheckConstraint ; `save()` n'appelle pas les validators → passer par ModelForm ou `full_clean()`.
- Un rendez-vous passé doit rester modifiable (ajout d'ordonnance, confirmation/annulation).

## Données de test
- Médecins : dr.ahmed, dr.sarah, dr.mohamed, dr.amira — Patients : patient1 à patient4 — Superusers : saif, sifo.
- Spécialités : Cardiologie, Dermatologie, Pédiatrie.
- Mot de passe des comptes de test : `Test12345!`.

## État d'avancement (mis à jour le 2026-12-11)
- ✅ Étapes 1 à 4 terminées et validées par l'utilisateur. Étape 5 (espace médecin) terminée, 62 tests OK, mais **pas encore testée/validée par l'utilisateur** : lui demander son retour avant de commencer l'étape 6.
- Dernier commit poussé : `b3385cf` (étapes 1 à 4). L'étape 5 est à committer/pousser par l'utilisateur (il lance lui-même les commandes git, dans cmd).
- ▶️ **Prochaine étape : 6 — API REST avec Django REST Framework** (installer `djangorestframework` via uv/pip, l'ajouter au pyproject/requirements, serializers, viewsets, permissions par rôle, réutiliser `AppointmentApp/rules.py`).
- Puis étape 7 : finalisation (sécurité, validations, tests, responsive).

### Décisions en attente (proposées, non faites)
- Ajouter un `ImageField` à Specialty (photos de l'accueil attribuées à tour de rôle) → nécessite une migration.
- Rendre la UniqueConstraint conditionnelle (ignorer les RDV annulés) → nécessite une migration.
- Écarts avec l'énoncé à signaler à la validation : nom de la base (`db.sqlite3` au lieu du nom de la classe), Python 3.11 au lieu de 3.12, venv `.venv` (uv) au lieu de `env`.

## Feuille de route (dans cet ordre)
1. Front Office : accueil professionnel et responsive, spécialités et médecins dynamiques.
2. Authentification : connexion, inscription patient, déconnexion, redirection selon le rôle (Doctor / Patient / admin), protection des pages privées.
3. Médecins : liste, profil, spécialités.
4. Rendez-vous (patient) : prise de RDV (médecin + date/heure + motif), anti-conflit, consultation, annulation selon règles.
5. Espace médecin : ses RDV, confirmer/annuler, infos patient, dépôt d'ordonnance PDF.
6. API REST avec Django REST Framework.
7. Finalisation : sécurité, validations, tests, responsive.

## Règles de travail (TRÈS IMPORTANT)
- **Une seule tâche à la fois.** Après chaque tâche, s'arrêter et attendre la confirmation de l'utilisateur.
- Lire les fichiers concernés avant de modifier ; vérifier la cohérence modèles ↔ formulaires ↔ vues ↔ URLs ↔ templates.
- Ne pas modifier ce qui fonctionne sans accord. Ne pas toucher aux modèles/migrations existants sauf nécessité expliquée.
- **Ne jamais supprimer `db.sqlite3` ni les migrations.** Pas de `git push`, `git reset` ni commande destructive sans accord.
- Après chaque modification : lancer `python manage.py check` et indiquer l'URL à tester.
- Expliquer chaque changement en français : fichier, rôle, pourquoi (l'utilisateur doit pouvoir défendre son travail).
- Templates : `base.html` + `{% extends %}` ; CSS/JS dans `static/` plutôt qu'en ligne.
- Si une commande échoue : diagnostiquer et corriger avant de continuer.
