# agy-statusline

Barra de estado para [Antigravity CLI](https://antigravity.google/docs/cli/statusline/) con contexto, consumo, actividad, Git y cuotas por proveedor. Se ajusta al ancho de la terminal y funciona con la biblioteca estándar de Python.

![Vista previa con datos simulados de demo.json](screenshots/preview.png)

## Probar sin instalar

Desde la raíz del repositorio, usa Python 3.9 o posterior con una terminal UTF-8 compatible con colores ANSI. Git y Nerd Fonts son opcionales.

En Linux, macOS o WSL ejecuta

```sh
python3 statusline.py < demo.json
```

En Windows con PowerShell ejecuta

```powershell
Get-Content -Raw demo.json | py -3 -X utf8 statusline.py
```

## Instalar y actualizar

Necesitas una versión de agy que admita comandos personalizados en `statusLine`. Usa el mismo entorno que ejecuta agy. Si usas WSL, realiza la instalación dentro de WSL.

| Plataforma | Instalar | Desinstalar |
| --- | --- | --- |
| Linux, macOS y WSL | `./install.sh` | `./uninstall.sh` |
| Windows PowerShell | `.\install.ps1` | `.\uninstall.ps1` |
| Python directo | `python install.py` | `python install.py --uninstall` |

El instalador enlaza el intérprete y el script mediante rutas absolutas. **Conserva la carpeta del repositorio y el intérprete en su ubicación**. Reinicia agy tras instalar o desinstalar. Para mover el repositorio, desinstala antes de moverlo y vuelve a instalar después.

Si clonaste el proyecto desde un remoto, ejecuta `git pull --ff-only` para actualizar. El siguiente refresco usará el código nuevo. Revisa los cambios antes de actualizar porque agy ejecuta el script con los permisos de tu usuario.

### Respaldo y restauración

El instalador actualiza la clave `statusLine` en `~/.gemini/antigravity-cli/settings.json`. Cuando existe el archivo, guarda una copia completa `settings.json.<fecha en nanosegundos>.bak` en esa carpeta. Mantén esos respaldos privados.

La desinstalación usa `agy-statusline.restore.json` para recuperar la clave anterior y conserva otros ajustes posteriores. Si otra herramienta cambió la clave, el instalador se detiene para evitar sobrescribirla. En ese caso compara el respaldo con el archivo actual y recupera solo la clave que necesites.

## Personalizar

Crea `local.json` junto a `statusline.py` con las preferencias que quieras cambiar. Git ignora este archivo. Los valores predeterminados están en [config.json](config.json).

```json
{
  "theme": "nord",
  "icons": false,
  "third_party_label": "3P",
  "cost": false
}
```

- Elige `tokyo-night`, `catppuccin` o `nord`. Para crear otro tema, copia un JSON de `themes/`, edita sus colores hexadecimales y usa su nombre sin extensión.
- Desactiva `icons` si no tienes Nerd Font. La barra conserva los caracteres Unicode del árbol.
- Usa `false` para ocultar `git`, `tokens`, `cache`, `cost`, `activity` o `quotas` por separado.
- La etiqueta Claude representa la cuota compartida `3p`. Cámbiala si tu cuenta incluye otros modelos de terceros.

## Leer la barra

La cabecera muestra la ruta absoluta del directorio de trabajo que informa agy (`workspace.current_dir`). Si falta, usa la raíz del proyecto (`workspace.project_dir`) o el directorio de inicio (`cwd`). Cuando hay poco espacio, reserva sitio para el modelo, Git y el estado del agente. Abrevia la ruta desde la izquierda, por ejemplo `…/atlas/src`, o la oculta si no cabe.

| Indicador | Significado |
| --- | --- |
| Context | Porcentaje usado y estimación de tokens ocupados sobre capacidad. Amarillo desde 65 % y rojo desde 85 %. |
| ↓ / ↑ | Tokens de entrada y salida acumulados según agy. |
| Cache | Tokens leídos de caché en el uso actual. |
| ≈$ | Coste estimado en USD cuando agy lo reporta. La factura puede variar. |
| Agents, Tasks, Queue, Artifacts | Subagentes activos, tareas en segundo plano, mensajes pendientes y artefactos generados. |
| 5h / 7d | Cuota disponible y tiempo hasta el reinicio. Amarillo por debajo de 50 % y rojo por debajo de 20 %. |
| Git | Rama o commit, cambios preparados (+), cambios sin preparar (~) y entradas nuevas (?). Se omite si Git tarda más de 120 ms. |

La barra recibe el JSON de agy por entrada estándar. No almacena conversaciones ni envía métricas. Los campos opcionales se ocultan si faltan datos o espacio. Antes de la primera respuesta puede aparecer `Context N/D`.

## Pruebas

```sh
python3 -m unittest discover -s tests -v
```

Las pruebas de instalación usan directorios temporales. GitHub Actions incluye Linux, macOS y Windows.
