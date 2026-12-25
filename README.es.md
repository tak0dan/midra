[English](README.md) | [Українська](README.uk.md) | [Español](README.es.md) | [Français](README.fr.md)

# Midra

Midra es un Sun beta de SunshineOS basado en Gentoo. Portage sigue siendo el gestor
de paquetes; midra-pacman es un pequeño front end de compatibilidad para los comandos
habituales de pacman. La entrada de la Starmap se puede elegir (beta, solo en línea); un sistema instalado arranca hasta el inicio de sesión de Plasma en QEMU, y la ruta del instalador (Calamares, GRUB) aún se está verificando.

Este repositorio contiene un prototipo temprano y aislado:

- bin/midra-pacman traduce un subconjunto revisado de la sintaxis de pacman a vectores argv
  de Portage. Imprime un plan por defecto. --execute es explícito, y los cambios de
  paquetes conservan la confirmación --ask de Portage.
- bin/midra-stage3 verifica un archivo Stage 3 descargado localmente con un llavero de
  publicación de Gentoo y una firma proporcionados por quien lo invoca. Comprueba rutas y
  enlaces antes de extraer. --extract solo funciona en un directorio vacío bajo el
  directorio temporal del sistema.

El ayudante de Stage 3 **no** particiona discos, configura un kernel, instala un
cargador de arranque, configura un escritorio ni produce un sistema arrancable. No está listo
para Calamares, la Starmap ni una ISO. Nada de esto cambia el instalador actual de SunshineOS.

## Requisitos

- Python 3.11 o superior
- GNU tar, gpgv y un llavero de publicación de Gentoo establecido mediante un
  procedimiento de confianza de Gentoo
- En un sistema Gentoo, Portage (emerge, emaint) y ayudantes de consulta
  (app-portage/portage-utils para qlist, app-portage/gentoolkit para equery)
  para las operaciones de compatibilidad correspondientes

## Probar la sintaxis de pacman sin ejecutarla

```sh
bin/midra-pacman pacman -Syu
bin/midra-pacman pacman -S www-client/firefox
bin/midra-pacman pacman -Rns www-client/firefox
```

Por defecto imprimen planes de comandos traducidos. Para ejecutar un plan en un sistema
Gentoo ya instalado, añade --execute; Portage sigue preguntando antes de cambiar
paquetes. Las anulaciones de raíz/configuración, los archivos de paquetes locales de Arch, las operaciones
de limpieza de caché y las opciones de pacman no admitidas fallan de forma segura.

## Prototipo de Stage 3

El ayudante toma rutas proporcionadas por el operador, o puede obtener el Stage 3
oficial actual de OpenRC usando un llavero de Gentoo ya de confianza:

```sh
bin/midra-stage3 \
  --archive /path/to/stage3-amd64-openrc-DATE.tar.xz \
  --signature /path/to/stage3-amd64-openrc-DATE.tar.xz.asc \
  --keyring /path/to/trusted-gentoo-release-keys.gpg \
  --target /tmp/midra-stage3-root
```

Para la ruta por red, usa `--fetch-current --keyring ... --target ...` en lugar de
`--archive` y `--signature`. El puntero latest de Gentoo, firmado en texto claro,
se verifica primero con ese llavero; luego se descargan el archivo indicado y su `.asc`
desde HTTPS `distfiles.gentoo.org`; la firma del archivo se comprueba con el mismo
llavero antes de inspeccionar su contenido. Las descargas tienen límites estrictos de
tamaño, host, nombre de archivo y tiempo de espera, y se eliminan tras el comando.
No se descargan claves ni se añaden a la confianza. El llavero de confianza debe prepararse
por separado mediante el procedimiento de confianza documentado de Gentoo.

El comando verifica e imprime un plan. Añade --extract solo para un destino
temporal vacío. No apuntes este prototipo a un disco ni a un sistema instalado.

## Pruebas

```sh
python3 -m unittest discover -s tests -v
```

Las pruebas usan comandos gpgv/Portage falsos y archivos temporales sintéticos. No
descargan artefactos de Gentoo ni contactan con repositorios de paquetes.

## Notas de investigación

Véase docs/GENTOO-BOOTSTRAP.md para la distinción entre la ISO en vivo mínima de Gentoo y su
sistema de archivos raíz Stage 3, la verificación de artefactos y las siguientes
etapas de implementación.
