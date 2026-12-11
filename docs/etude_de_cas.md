# Étude de cas — Gestion des Rendez-vous d'un Cabinet Médical (AU 2026-2027)

Étude de cas

L'objectif de cet atelier est de développer une application web de
gestion des rendez-vous d'un cabinet médical en utilisant le Framework
Django, pour les parties Back-Office et Front-Office, ainsi qu'une API
REST exposée via Django REST Framework.

L'application s'articule autour de quatre entités métier - **Doctor**,
**Patient**, **Specialty** et **Appointment** - dont deux (Doctor et
Patient) héritent d'un **modèle utilisateur personnalisé User**. Une
table centrale de rendez-vous relie un médecin et un patient, et une
relation many-to-many de classification relie les médecins à leurs
spécialités.

Le diagramme de classes d'analyse est le suivant :


> Diagramme de classes : User (AccountApp) hérite d'AbstractUser ; Doctor et Patient héritent de User ; Doctor * — * Specialty ; Appointment * — 1 Doctor et * — 1 Patient ; enum Status.


*Diagramme de classes d'analyse*

Associations entre les classes :

| **Classe source** | **Classe cible** | **Multiplicité** | **Rôle / Nom**                             |
|-------------------|------------------|------------------|--------------------------------------------|
| Appointment       | Doctor           | \* — 1           | praticien (champ doctor)                   |
| Appointment       | Patient          | \* — 1           | demandeur (champ patient)                  |
| Doctor            | Specialty        | \* — \*          | ManyToManyField simple (champ specialties) |
| Doctor            | User             | héritage         | héritage multi-tables (lien user_ptr)      |
| Patient           | User             | héritage         | héritage multi-tables (lien user_ptr)      |
| User              | AbstractUser     | héritage         | classe abstraite de Django (aucune table)  |

**Un modèle utilisateur personnalisé (User) :** le projet définit son
propre modèle User dans l'application « AccountApp ». Il hérite de
AbstractUser (fourni par Django) sans rien ajouter.

**Doctor et Patient héritent tous deux de « User » (héritage
multi-tables) :** chaque médecin et chaque patient est aussi un
utilisateur et dispose donc d'un username, d'un mot de passe, d'un
email, d'un prénom (first_name) et d'un nom (last_name), qu'il ne faut
pas redéclarer.

**Appointment est une entité associative autonome :** elle possède son
propre identifiant et deux clés étrangères simples (vers Doctor et vers
Patient). Conceptuellement, elle relie médecins et patients, mais un
même couple médecin-patient peut avoir plusieurs rendez-vous : on ne la
modélise donc ni par un ManyToManyField ni par une classe through. La
seule relation ManyToManyField du modèle relie Doctor et Specialty,
directement (sans through personnalisé).

I. Mise en place du projet

- Django 5.2 (version LTS)

- Python 3.12

- Créer un environnement virtuel nommé « env »

- Créer un projet nommé « GestionCabinetMedical »

- Créer deux applications (le suffixe « App » évite toute confusion
  entre le nom d'une application et celui d'un modèle) :

  - **AccountApp** : modèles User, Doctor, Patient et Specialty ;

  - **AppointmentApp** : modèle Appointment.

- Ajouter les deux applications à INSTALLED_APPS et déclarer le modèle
  utilisateur dans « settings.py », **avant toute migration** :
  AUTH_USER_MODEL = 'AccountApp.User'.

II\. Génération de la base de données

1.  Développer les entités dans les fichiers « models.py » des deux
    applications en se basant sur le diagramme de classes ci-dessus et
    en respectant les contraintes suivantes :

- Dans « **AccountApp/models.py** » :

  - Définir le modèle User, qui hérite de **AbstractUser** (from
    django.contrib.auth.models import AbstractUser). Il ne contient
    aucun champ supplémentaire (pass) mais constitue le point
    d'extension du projet.

  - Les modèles « **Doctor** » et « **Patient** » héritent tous deux de
    ce modèle **User**. Les attributs hérités ne doivent pas être
    redéclarés : le nom et le prénom du patient correspondent à
    last_name et first_name.

- On conserve la clé primaire **id** héritée (lien user_ptr), de sorte
  que patient.pk == request.user.pk. Les identifiants métier sont
  déclarés uniques.

- Dans « **Doctor** »,

  - le numéro d'inscription à l'ordre **license_number** a une longueur
    fixe égale à 6 (max_length=6, unique=True et MinLengthValidator(6))
    ;

- Dans « **Patient** »,

  - le numéro de **CIN** (national_id) est composé d'exactement 8
    chiffres (max_length=8, unique=True et RegexValidator(r'^\d{8}\$')).

  - L'attribut **phone** doit respecter le format à 8 chiffres ;
    utiliser un **RegexValidator** (r'^\d{8}\$').

    - birth_date doit être antérieure à la date du jour :

      - <u>Méthode 1 :</u> écrire une fonction validator (par exemple
        validate_past_date(value), comparant avec timezone.localdate())
        et l'ajouter au champ.

      - <u>Méthode 2 :</u> validation dans clean().

- Le modèle « **Specialty** » ne contient qu'un seul champ **name**,
  représentant une liste ouverte (ex. Cardiologie, Dermatologie,
  Pédiatrie) ; il est relié à Doctor par un ManyToManyField classique
  (sans classe intermédiaire), car aucune donnée supplémentaire n'est
  portée par la relation.

- Dans «**AppointmentApp** **/models.py** » :

> Le modèle « **Appointment** » doit respecter les contraintes suivantes
> :

- **reason** doit être de type TextField.

- **prescription** doit être de type FileField (pièce jointe scannée,
  déposée par le médecin après la consultation) : elle est donc
  facultative (blank=True), avec upload_to='prescriptions/' et un
  validator limitant l'extension à .pdf (FileExtensionValidator).

> Configurer **MEDIA_URL** et **MEDIA_ROOT** dans **settings.py**.

- **status** doit représenter une liste de choix : PENDING (En attente),
  CONFIRMED (Confirmé), CANCELLED (Annulé), avec PENDING comme valeur
  par défaut.

> Définir une classe Status(models.TextChoices).

- **duration_minutes** (PositiveIntegerField, default=30).

- **created_at** (auto_now_add=True) et **updated_at** (auto_now=True)
  sont renseignées automatiquement.

- Appointment possède deux clés étrangères distinctes : doctor
  (ForeignKey vers 'AccountApp.Doctor') et patient (ForeignKey vers
  'AccountApp.Patient') - ce ne sont pas des rôles symétriques d'une
  seule relation, mais deux relations one-to-many indépendantes.

- **appointment_date** doit être postérieure à la date et l'heure
  actuelles : implémenter cette règle dans la méthode clean() du modèle,
  en comparant avec django.utils.timezone.now(). La règle s'applique à
  la création ou lorsque la date est modifiée : un rendez-vous passé
  doit rester modifiable (par exemple pour ajouter l'ordonnance).

- Déclarer la classe Meta dans laquelle on définit la contrainte
  d'unicité : un même médecin ne peut pas avoir deux rendez-vous à la
  même appointment_date. Utiliser UniqueConstraint (forme recommandée,
  qui remplace unique_together), et trier les rendez-vous par
  appointment_date :

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<tbody>
<tr class="odd">
<td><p><strong>Remarques.</strong> La règle « appointment_date
postérieure à maintenant » ne doit pas être déclarée comme
CheckConstraint dans Meta : une contrainte de base de données ne peut
pas dépendre de l'heure courante (SQLite refuse Now() dans un CHECK, et
datetime.now() serait figé à la date de génération de la migration).
Elle empêcherait en outre de confirmer ou d'annuler un rendez-vous déjà
passé.</p>
<p>Les validators et clean() sont exécutés par les formulaires
(ModelForm, admin) et par full_clean(), mais pas par save().</p>
<p>Partout où le code doit désigner le modèle utilisateur, on utilise
settings.AUTH_USER_MODEL (dans les modèles) ou get_user_model()
(ailleurs), jamais django.contrib.auth.models.User.</p>
<p>national_id et license_number sont des identifiants métier : ils ne
doivent pas être modifiés après la création (voir get_readonly_fields()
dans l'admin).</p></td>
</tr>
</tbody>
</table>

2.  Modifier le fichier « **settings.py** » afin que le nom de la base
    de données porte le nom de votre classe.

3.  Générer les fichiers de migration via la commande « **python
    manage.py makemigrations AccountApp AppointmentApp** » ou bien «
    **uv run python manage.py makemigrations AccountApp AppointmentApp**
    » .

4.  Générer le schéma de la base de données via la commande **« python
    manage.py migrate** » ou bien **« uv run python manage.py migrate**
    ».
