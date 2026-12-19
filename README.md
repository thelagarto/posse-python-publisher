# POSSE Python Publisher

Escribe en español con Neovim y publica desde Linux. El programa y las publicaciones son dos repositorios distintos. La carpeta del programa se puede renombrar. Tras moverla, vuelve a crear el entorno virtual.

## Preparación

Requiere Python 3.10 o posterior con venv, Git, curl, Neovim, ImageMagick y un proxy SOCKS5 de Tor operativo. La disponibilidad de nostr-sdk depende de la arquitectura. Desde la carpeta clonada ejecuta:

```bash
./install.sh --sistema
./posse.py doctor
./posse.py new --dry-run
```

Omite --sistema si ya tienes los paquetes del sistema. El instalador usa sudo únicamente para el gestor de paquetes apt, dnf o pacman. Configura Tor por separado. El diagnóstico local no verifica la red. Puedes ejecutar el programa por su ruta absoluta desde cualquier directorio.

En Tails usa una sesión con contraseña de administración si necesitas instalar paquetes. Trabaja fuera del almacenamiento persistente. Respeta las restricciones de red del sistema, también para GitHub. Comprueba el puerto SOCKS disponible. La compatibilidad con Tails requiere prueba en el equipo. Si cierras la sesión se perderán borradores, clave, registros y operaciones pendientes. Una publicación parcial ya enviada puede seguir siendo pública.

## Identidad y configuración

1. Crea en GitHub el repositorio público independiente publicaciones, con rama principal main. Puede estar vacío. Selecciona Pages → Deploy from a branch → main → /docs cuando exista la carpeta. Si el primer envío queda esperando a Pages, activa esa opción y ejecuta resume con el slug.
2. En config.local.toml introduce usuario de GitHub, nombre y correo noreply exacto de tu cuenta. Esos datos de autor se hacen públicos en cada commit. Ajusta tor.proxy si hace falta. Un proxy SOCKS arbitrario no garantiza que estés usando Tor.
3. En keys/autor.key escribe una línea con npub hexpub nsec separadas por espacios. Usa un editor sin historial ni copia de respaldo. No compartas la clave ni la incluyas en Git. No reutilices el token de GitHub como clave Nostr.
4. Genera un token de acceso preciso limitado a publicaciones con permiso Contents de lectura y escritura. Al hacer push, escribe el usuario y pega el token como contraseña en la terminal. Git se ejecuta sin ayudante de credenciales. El programa clona publicaciones si falta.
5. Comprueba las listas públicas relays/relays.txt y blossom/servers.txt. Las subidas y los eventos se firman con la misma identidad.

```bash
nvim -n -i NONE -u NONE -c 'set nobackup nowritebackup noundofile' keys/autor.key
chmod 600 keys/autor.key
./posse.py check-key
./posse.py new
```

## Escritura

Completa todos los campos. Usa un slug permanente como wifi-en-casa y una categoría entre hack, bitcoin, nostr, privacidad, linux y think. Las opciones de la plantilla se generan desde [colores] en config.toml. Cada fondo usa formato #RRGGBB y el texto se ajusta automáticamente a blanco o negro. Las etiquetas se escriben como [wifi, redes]. El contador es informativo e incluye encabezados. En Neovim usa ]s y [s para navegar y z= para sugerencias. Si falta el diccionario español vuelve a ejecutar el instalador con acceso a Internet.

Al salir de Neovim revisa el contenido y elige P, E o G. En modo --dry-run, P genera una vista local en state/preview/docs sin firmar ni conectar. Los borradores nuevos se guardan por fecha y hora. Usa el nombre que muestra drafts.

```bash
./posse.py drafts
./posse.py edit NOMBRE
./posse.py publish NOMBRE --dry-run
./posse.py publish NOMBRE
./posse.py edit wifi-en-casa
./posse.py update wifi-en-casa
./posse.py resume wifi-en-casa
```

edit SLUG recupera un artículo publicado como borrador para corregirlo. Conserva su slug. Las correcciones actualizan la página y el evento 30023 sin otro anuncio. El Kind 1 contiene título, resumen, referencia naddr y etiquetas. No se distribuye a otras redes.

Las operaciones reales son públicas. Usa solo Markdown de confianza, pues se admite HTML incrustado. No incluyas datos privados en la cabecera. La web y Nostr vinculan tus identidades. Git conserva versiones anteriores. El programa espera dos confirmaciones distintas en hasta tres intentos por evento. Si falla, usa resume SLUG en la misma instalación antes de editar o cambiar de máquina. El estado local contiene el texto y eventos firmados. Los registros están en log/log.jsonl. No publiques estas carpetas ni fuerces su inclusión en Git.

## Pruebas

```bash
.venv/bin/python -m unittest discover -s tests
```

Utilizan directorios temporales, identidades efímeras y repositorios locales. No publican en Internet.

## Diagnóstico de Tor

Ejecuta `./posse.py check-tor` para consultar check.torproject.org mediante el proxy SOCKS5 configurado y probar los relays por ese proxy. No lee la clave ni publica eventos. Dos conexiones permiten continuar las pruebas, pero no garantizan la aceptación de publicaciones.

Usa `./posse.py check-blossom` para comprobar Tor y consultar por HTTPS cada ruta /upload con HEAD. Una respuesta HTTP confirma conectividad, incluso si rechaza HEAD. Esta prueba no envía imágenes ni credenciales.

Con `./posse.py test-blossom --dry-run` se genera una portada neutra local. Sin --dry-run, escribe SUBIR solo si aceptas que el servidor elegido reciba tu identidad pública y pueda conservar la imagen. Se comprueba Tor, se firma la autorización y se verifica la descarga por tamaño y SHA256. No se publica en relays ni en GitHub.

La simulación de un artículo guarda los eventos en `state/preview/nostr/SLUG.json`. Usa claves efímeras y una URL ficticia. La referencia naddr cambiará al publicar con tu identidad. Las correcciones solo simulan el evento 30023.

## Estadísticas

Ejecuta `./posse.py stats` para consultar la copia local. POSSE incluye las estadísticas en el README de publicaciones en el mismo commit que cada artículo o corrección. Conserva el texto que escribas fuera de los marcadores de estadísticas. El README muestra la última actualización y la terminal recalcula las rachas al consultar.

La meta es de 365 artículos por año natural. Se usa la fecha de la cabecera Markdown, sin fechas futuras. Conserva la fecha al corregir. La racha cuenta días consecutivos, puede cruzar el año y sigue activa hasta que termine el día posterior a la última publicación. La lectura se estima a 200 palabras por minuto.
