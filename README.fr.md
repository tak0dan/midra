[English](README.md) | [Українська](README.uk.md) | [Español](README.es.md) | [Français](README.fr.md)

# Midra

Midra est un Sun bêta de SunshineOS basé sur Gentoo. Portage reste le gestionnaire
de paquets ; midra-pacman est une petite interface de compatibilité pour les commandes
pacman familières. L'entrée de la Starmap est sélectionnable (bêta, en ligne uniquement) ; un système installé démarre jusqu'à l'écran de connexion Plasma dans QEMU, et le chemin de l'installateur (Calamares, GRUB) est encore en cours de vérification.

Ce dépôt contient un prototype précoce et isolé :

- bin/midra-pacman traduit un sous-ensemble relu de la syntaxe pacman en vecteurs argv
  de Portage. Il affiche un plan par défaut. --execute est explicite, et les changements
  de paquets conservent la confirmation --ask de Portage.
- bin/midra-stage3 vérifie une archive Stage 3 téléchargée localement avec un trousseau
  de publication Gentoo et une signature fournis par l'appelant. Il contrôle les chemins et
  les liens avant l'extraction. --extract ne fonctionne que dans un répertoire vide sous le
  répertoire temporaire du système.

L'assistant Stage 3 ne partitionne **pas** les disques, ne configure pas de noyau, n'installe pas
de chargeur d'amorçage, ne configure pas de bureau et ne produit pas de système amorçable. Il n'est pas prêt
pour Calamares, la Starmap ou une ISO. Rien ici ne modifie l'installateur actuel de SunshineOS.

## Prérequis

- Python 3.11 ou plus récent
- GNU tar, gpgv et un trousseau de publication Gentoo établi par une procédure
  de confiance de Gentoo
- Sur un système Gentoo, Portage (emerge, emaint) et des assistants de requête
  (app-portage/portage-utils pour qlist, app-portage/gentoolkit pour equery)
  pour les opérations de compatibilité correspondantes

## Essayer la syntaxe pacman sans l'exécuter

```sh
bin/midra-pacman pacman -Syu
bin/midra-pacman pacman -S www-client/firefox
bin/midra-pacman pacman -Rns www-client/firefox
```

Par défaut, elles affichent des plans de commandes traduits. Pour exécuter un plan sur un système
Gentoo déjà installé, ajoutez --execute ; Portage demande toujours confirmation avant de modifier des
paquets. Les surcharges de racine/configuration, les fichiers de paquets Arch locaux, les opérations
de vidage de cache et les options pacman non prises en charge échouent de façon sûre.

## Prototype Stage 3

L'assistant prend des chemins fournis par l'opérateur, ou peut récupérer le Stage 3 OpenRC
officiel actuel à l'aide d'un trousseau Gentoo déjà approuvé :

```sh
bin/midra-stage3 \
  --archive /path/to/stage3-amd64-openrc-DATE.tar.xz \
  --signature /path/to/stage3-amd64-openrc-DATE.tar.xz.asc \
  --keyring /path/to/trusted-gentoo-release-keys.gpg \
  --target /tmp/midra-stage3-root
```

Pour le chemin réseau, utilisez `--fetch-current --keyring ... --target ...` à la place de
`--archive` et `--signature`. Le pointeur latest de Gentoo, signé en clair,
est d'abord vérifié avec ce trousseau, puis l'archive nommée et son `.asc` sont téléchargés
depuis HTTPS `distfiles.gentoo.org` ; la signature de l'archive est vérifiée avec le même
trousseau avant que son contenu soit inspecté. Les téléchargements ont des limites strictes de
taille, d'hôte, de nom de fichier et de délai, et sont supprimés après la commande.
Aucune clé n'est téléchargée ni ajoutée à la confiance. Le trousseau de confiance doit être préparé
séparément selon la procédure de confiance documentée de Gentoo.

La commande vérifie et affiche un plan. Ajoutez --extract uniquement pour une cible
temporaire vide. Ne pointez pas ce prototype vers un disque ou un système installé.

## Tests

```sh
python3 -m unittest discover -s tests -v
```

Les tests utilisent de faux gpgv/Portage et des archives temporaires synthétiques. Ils
ne téléchargent pas d'artefacts Gentoo et ne contactent pas de dépôts de paquets.

## Notes de recherche

Voir docs/GENTOO-BOOTSTRAP.md pour la distinction entre l'ISO live minimale de Gentoo et son
système de fichiers racine Stage 3, la vérification des artefacts et les prochaines
étapes d'implémentation.
